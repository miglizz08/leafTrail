import csv
import re
import sqlite3
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from io import BytesIO, StringIO
from xml.sax.saxutils import escape
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from flask import Flask, Response, abort, jsonify, redirect, render_template, request, url_for
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    LongTable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from database.connection import DatabaseConfigurationError, get_connection, get_database_path, init_db


app = Flask(__name__)
app.config["DATABASE_PATH"] = get_database_path()
init_db(app.config["DATABASE_PATH"])

CATEGORIES = {
    "alimentacao",
    "transporte",
    "lazer",
    "contas_assinaturas",
    "outros",
}
CATEGORY_LABELS = {
    "alimentacao": "Alimentação",
    "transporte": "Transporte",
    "lazer": "Lazer",
    "contas_assinaturas": "Contas & Assinaturas",
    "outros": "Outros",
}
try:
    LOCAL_TIMEZONE = ZoneInfo("America/Sao_Paulo")
except ZoneInfoNotFoundError:
    LOCAL_TIMEZONE = None


def local_today():
    if LOCAL_TIMEZONE is None:
        return date.today()
    return datetime.now(LOCAL_TIMEZONE).date()


def serialize_expense(expense):
    return {
        "id": expense["id"],
        "description": expense["descricao"] or "Sem descrição",
        "category": expense["categoria"],
        "category_label": CATEGORY_LABELS.get(expense["categoria"], expense["categoria"]),
        "date": expense["data"].isoformat(),
        "amount": float(expense["valor"]),
    }


def expense_from_row(row):
    expense = dict(row)
    if isinstance(expense["data"], str):
        expense["data"] = date.fromisoformat(expense["data"])
    return expense


def expense_period_payload(expenses, period, today, selected_week=0):
    serialized = [serialize_expense(expense) for expense in expenses]
    category_totals = defaultdict(Decimal)
    month_totals = defaultdict(Decimal)
    month_end = date(today.year + (today.month == 12), today.month % 12 + 1, 1) - timedelta(days=1)
    month_start = today.replace(day=1)

    for item in serialized:
        month_totals[item["date"][:7]] += Decimal(str(item["amount"]))

    if period == "daily":
        selected_expenses = [item for item in serialized if item["date"] == today.isoformat()]
        for item in selected_expenses:
            category_totals[item["category"]] += Decimal(str(item["amount"]))
        chart = [{"label": CATEGORY_LABELS[key], "value": float(value)} for key, value in category_totals.items()]
        range_label = today.strftime("%d/%m/%Y")
        table_mode = "expenses"
    elif period == "weekly":
        selected_week = selected_week or min((today.day - 1) // 7 + 1, 4)
        week_start = month_start + timedelta(days=(selected_week - 1) * 7)
        week_end = month_end if selected_week == 4 else min(week_start + timedelta(days=6), month_end)
        selected_expenses = [item for item in serialized if week_start.isoformat() <= item["date"] <= week_end.isoformat()]
        for item in selected_expenses:
            category_totals[item["category"]] += Decimal(str(item["amount"]))
        chart = []
        for week_number in range(1, 5):
            start = month_start + timedelta(days=(week_number - 1) * 7)
            end = month_end if week_number == 4 else min(start + timedelta(days=6), month_end)
            amount = sum((Decimal(str(item["amount"])) for item in serialized if start.isoformat() <= item["date"] <= end.isoformat()), Decimal("0.00"))
            chart.append({"label": f"Sem {week_number}", "value": float(amount)})
        range_label = f"{week_start.day:02d}–{week_end.day:02d}/{today.month:02d}"
        table_mode = "categories"
    else:
        selected_expenses = [item for item in serialized if item["date"].startswith(today.strftime("%Y-%m"))]
        for item in selected_expenses:
            category_totals[item["category"]] += Decimal(str(item["amount"]))
        chart = []
        for offset in range(5, -1, -1):
            month_date = month_start
            for _ in range(offset):
                month_date = (month_date - timedelta(days=1)).replace(day=1)
            month_key = month_date.strftime("%Y-%m")
            chart.append({"label": month_date.strftime("%b"), "date": month_key, "value": float(month_totals[month_key])})
        range_label = today.strftime("%m/%Y")
        table_mode = "expenses"

    total = sum((Decimal(str(item["amount"])) for item in selected_expenses), Decimal("0.00"))
    current_month_total = month_totals[today.strftime("%Y-%m")]
    previous_month_date = (month_start - timedelta(days=1)).replace(day=1)
    previous_month_total = month_totals[previous_month_date.strftime("%Y-%m")]
    month_change_pct = None
    if previous_month_total:
        month_change_pct = float((current_month_total - previous_month_total) / previous_month_total * 100)
    categories = [
        {"key": key, "label": CATEGORY_LABELS.get(key, key), "total": float(value)}
        for key, value in sorted(category_totals.items(), key=lambda item: item[1], reverse=True)
    ]

    return {
        "period": period,
        "selected_week": selected_week if period == "weekly" else None,
        "range_label": range_label,
        "total": float(total),
        "expense_count": len(selected_expenses),
        "chart": chart,
        "categories": categories,
        "expenses": selected_expenses,
        "table_mode": table_mode,
        "month_change_pct": month_change_pct,
    }


def csv_text_cell(value):
    text = str(value or "")
    if text.lstrip(" \t\r\n").startswith(("=", "+", "-", "@")):
        return f"'{text}"
    return text


def format_csv_amount(value):
    amount = Decimal(str(value))
    whole, cents = f"{amount:.2f}".split(".")
    localized_whole = f"{int(whole):,}".replace(",", ".")
    return f"{localized_whole},{cents}"


def pdf_paragraph_text(value):
    text = str(value or "").replace("\r\n", "\n").replace("\r", "\n")
    text = "".join(
        character
        for character in text
        if character == "\n" or ord(character) >= 32
    )
    return escape(text.replace("\t", "    ")).replace("\n", "<br/>")


@app.template_filter("brl")
def format_brl(value):
    whole, cents = f"{value:.2f}".split(".")
    whole_with_separators = f"{int(whole):,}".replace(",", ".")
    return f"R$ {whole_with_separators},{cents}"


@app.template_filter("expense_date")
def format_expense_date(value):
    month_names = ("Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez")
    return f"{value.day:02d} {month_names[value.month - 1]} {value.year}"


def fetch_all_expenses():
    connection = None
    cursor = None
    try:
        connection = get_connection(app.config["DATABASE_PATH"])
        cursor = connection.cursor()
        cursor.execute(
            """SELECT data, valor, categoria, descricao
               FROM gastos
               ORDER BY data DESC, id DESC"""
        )
        return cursor.fetchall()
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()


@app.route("/api/dashboard")
def dashboard_api():
    period = request.args.get("period", "daily")
    if period not in {"daily", "weekly", "monthly"}:
        return jsonify({"error": "Período inválido."}), 400

    try:
        selected_week = int(request.args.get("week", "0"))
    except ValueError:
        return jsonify({"error": "Semana inválida."}), 400
    if not 0 <= selected_week <= 4:
        return jsonify({"error": "Semana deve estar entre 1 e 4."}), 400

    today = local_today()
    month_start = today.replace(day=1)
    six_month_start = (month_start.replace(day=1) - timedelta(days=1)).replace(day=1)
    for _ in range(4):
        six_month_start = (six_month_start - timedelta(days=1)).replace(day=1)
    start_date = today if period == "daily" else month_start if period == "weekly" else six_month_start

    connection = None
    cursor = None
    try:
        connection = get_connection(app.config["DATABASE_PATH"])
        cursor = connection.cursor()
        cursor.execute(
            """SELECT id, descricao, categoria, data, valor
               FROM gastos WHERE data >= ? AND data <= ?
               ORDER BY data DESC, id DESC""",
            (start_date.isoformat(), today.isoformat()),
        )
        expenses = [expense_from_row(row) for row in cursor.fetchall()]
    except (sqlite3.Error, DatabaseConfigurationError):
        app.logger.exception("Não foi possível carregar os dados da dashboard.")
        return jsonify({"error": "Não foi possível carregar os dados."}), 503
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()

    if period == "weekly" and selected_week == 0:
        selected_week = min((today.day - 1) // 7 + 1, 4)
    return jsonify(expense_period_payload(expenses, period, today, selected_week))


@app.route("/gastos/exportar.csv")
def export_expenses_csv():
    try:
        expenses = fetch_all_expenses()
    except (sqlite3.Error, DatabaseConfigurationError):
        app.logger.exception("Não foi possível exportar os gastos.")
        return "Não foi possível gerar o arquivo CSV.", 503

    output = StringIO(newline="")
    writer = csv.writer(output, delimiter=";", lineterminator="\r\n")
    writer.writerow(("Data", "Descrição", "Categoria", "Valor (R$)"))
    for expense in expenses:
        expense_date = expense["data"]
        if isinstance(expense_date, str):
            expense_date = date.fromisoformat(expense_date)
        category = CATEGORY_LABELS.get(expense["categoria"], expense["categoria"])
        writer.writerow(
            (
                expense_date.strftime("%d/%m/%Y"),
                csv_text_cell(expense["descricao"] or "Sem descrição"),
                csv_text_cell(category),
                format_csv_amount(expense["valor"]),
            )
        )

    response = Response(
        output.getvalue().encode("utf-8-sig"),
        content_type="text/csv; charset=utf-8",
    )
    response.headers["Content-Disposition"] = (
        f"attachment; filename=leaftrail-gastos-{local_today():%Y%m%d}.csv"
    )
    response.headers["Cache-Control"] = "no-store"
    return response


def build_expenses_pdf(expenses):
    buffer = BytesIO()
    page_margin = 14 * mm
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=page_margin,
        rightMargin=page_margin,
        topMargin=16 * mm,
        bottomMargin=19 * mm,
        title="Leaf Trail - Relatório de gastos",
        author="Leaf Trail",
    )
    palette = {
        "ink": colors.HexColor("#18181B"),
        "muted": colors.HexColor("#71717A"),
        "purple": colors.HexColor("#6C4EF7"),
        "line": colors.HexColor("#E4E4E7"),
        "surface": colors.HexColor("#F4F4F5"),
        "white": colors.white,
    }
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=getSampleStyleSheet()["Title"],
        fontName="Helvetica-Bold",
        fontSize=21,
        leading=25,
        alignment=0,
        textColor=palette["ink"],
        spaceAfter=3,
    )
    subtitle_style = ParagraphStyle(
        "ReportSubtitle",
        fontName="Helvetica",
        fontSize=10,
        leading=14,
        textColor=palette["muted"],
    )
    cell_style = ParagraphStyle(
        "ReportCell",
        fontName="Helvetica",
        fontSize=8.5,
        leading=11,
        textColor=palette["ink"],
        splitLongWords=1,
    )
    header_style = ParagraphStyle(
        "ReportHeader",
        parent=cell_style,
        fontName="Helvetica-Bold",
        textColor=palette["white"],
    )
    amount_style = ParagraphStyle(
        "ReportAmount",
        parent=cell_style,
        alignment=2,
        fontName="Helvetica-Bold",
    )
    summary_style = ParagraphStyle(
        "ReportSummary",
        fontName="Helvetica",
        fontSize=9,
        leading=13,
        textColor=palette["ink"],
    )

    total = sum(
        (Decimal(str(expense["valor"])) for expense in expenses),
        Decimal("0.00"),
    )
    story = [
        Paragraph("Leaf Trail", title_style),
        Paragraph("Relatório de gastos - histórico completo", subtitle_style),
        Paragraph(f"Gerado em {local_today():%d/%m/%Y}", subtitle_style),
        Spacer(1, 6 * mm),
    ]

    summary = Table(
        [[
            Paragraph(f"<b>Lançamentos</b><br/>{len(expenses)}", summary_style),
            Paragraph(f"<b>Total registrado</b><br/>{format_brl(total)}", summary_style),
        ]],
        colWidths=[91 * mm, 91 * mm],
    )
    summary.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), palette["surface"]),
                ("BOX", (0, 0), (-1, -1), 0.5, palette["line"]),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.extend((summary, Spacer(1, 7 * mm)))

    if not expenses:
        story.append(Paragraph("Nenhum gasto registrado.", cell_style))
    else:
        rows = [[
            Paragraph("Data", header_style),
            Paragraph("Descrição", header_style),
            Paragraph("Categoria", header_style),
            Paragraph("Valor", header_style),
        ]]
        for expense in expenses:
            expense_date = expense["data"]
            if isinstance(expense_date, str):
                expense_date = date.fromisoformat(expense_date)
            description = pdf_paragraph_text(expense["descricao"] or "Sem descrição")
            category = CATEGORY_LABELS.get(expense["categoria"], expense["categoria"])
            rows.append(
                [
                    expense_date.strftime("%d/%m/%Y"),
                    Paragraph(description, cell_style),
                    Paragraph(pdf_paragraph_text(category), cell_style),
                    Paragraph(format_brl(Decimal(str(expense["valor"]))), amount_style),
                ]
            )

        table = LongTable(
            rows,
            colWidths=[22 * mm, 78 * mm, 48 * mm, 34 * mm],
            repeatRows=1,
            hAlign="LEFT",
        )
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), palette["purple"]),
                    ("TEXTCOLOR", (0, 0), (-1, 0), palette["white"]),
                    ("GRID", (0, 0), (-1, -1), 0.35, palette["line"]),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [palette["white"], palette["surface"]]),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("ALIGN", (-1, 0), (-1, -1), "RIGHT"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 7),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(table)

    def draw_footer(canvas, doc):
        canvas.saveState()
        canvas.setStrokeColor(palette["line"])
        canvas.line(doc.leftMargin, 13 * mm, A4[0] - doc.rightMargin, 13 * mm)
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(palette["muted"])
        canvas.drawString(doc.leftMargin, 8 * mm, "Leaf Trail | Relatório de gastos")
        canvas.drawRightString(A4[0] - doc.rightMargin, 8 * mm, f"Página {doc.page}")
        canvas.restoreState()

    document.build(story, onFirstPage=draw_footer, onLaterPages=draw_footer)
    return buffer.getvalue()


@app.route("/gastos/exportar.pdf")
def export_expenses_pdf():
    try:
        expenses = fetch_all_expenses()
    except (sqlite3.Error, DatabaseConfigurationError):
        app.logger.exception("Não foi possível exportar os gastos em PDF.")
        return "Não foi possível gerar o arquivo PDF.", 503

    response = Response(
        build_expenses_pdf(expenses),
        content_type="application/pdf",
    )
    response.headers["Content-Disposition"] = (
        f"attachment; filename=leaftrail-gastos-{local_today():%Y%m%d}.pdf"
    )
    response.headers["Cache-Control"] = "no-store"
    return response


def validate_expense(form):
    description = form.get("descricao", "").strip()
    raw_amount = form.get("valor", "").strip()
    category = form.get("categoria", "")
    raw_date = form.get("data", "")

    if not description:
        raise ValueError("Informe uma descrição para o gasto.")

    if len(description) > 255:
        raise ValueError("A descrição deve ter no máximo 255 caracteres.")

    if not category or category not in CATEGORIES:
        raise ValueError("Selecione uma categoria válida.")

    try:
        expense_date = datetime.strptime(raw_date, "%Y-%m-%d").date()
    except ValueError as error:
        raise ValueError("Informe uma data válida.") from error

    if "," in raw_amount:
        valid_amount = re.fullmatch(r"(?:\d+|\d{1,3}(?:\.\d{3})+)(?:,\d{0,2})?", raw_amount)
        normalized_amount = raw_amount.replace(".", "").replace(",", ".")
    else:
        valid_amount = re.fullmatch(r"\d+(?:\.\d{1,2})?", raw_amount)
        normalized_amount = raw_amount

    if not valid_amount:
        raise ValueError("Informe um valor válido, com até duas casas decimais.")

    try:
        amount = Decimal(normalized_amount).quantize(Decimal("0.01"))
    except InvalidOperation as error:
        raise ValueError("Informe um valor válido.") from error

    if amount <= 0:
        raise ValueError("O valor deve ser maior que zero.")

    if amount > Decimal("99999999.99"):
        raise ValueError("O valor excede o limite permitido.")

    return expense_date, amount, category, description or None


def render_expense_form(error=None, status=200, *, is_edit=False, expense_id=None):
    return (
        render_template(
            "novo_gasto.html",
            today=date.today().isoformat(),
            form_data=request.form,
            error=error,
            is_edit=is_edit,
            expense_id=expense_id,
        ),
        status,
    )


@app.route("/")
def dashboard():
    connection = None
    cursor = None

    try:
        connection = get_connection(app.config["DATABASE_PATH"])
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT id, descricao, categoria, data, valor
            FROM gastos
            ORDER BY data DESC, id DESC
            """
        )
        expenses = [expense_from_row(row) for row in cursor.fetchall()]

        cursor.execute(
            "SELECT COALESCE(SUM(valor), 0) AS total, COUNT(*) AS expense_count FROM gastos"
        )
        totals = dict(cursor.fetchone())
        total = totals["total"]
        expense_count = totals["expense_count"]

    except (sqlite3.Error, DatabaseConfigurationError):
        app.logger.exception("Não foi possível carregar os gastos do banco de dados.")
        return render_template("dashboard.html", db_error=True), 503
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()

    return render_template(
        "dashboard.html",
        expenses=expenses,
        category_labels=CATEGORY_LABELS,
        total=total,
        expense_count=expense_count,
        success_message=(
            "Gasto atualizado com sucesso!"
            if request.args.get("atualizado") == "1"
            else "Gasto registrado com sucesso!"
            if request.args.get("salvo") == "1"
            else None
        ),
    )


@app.route("/novo-gasto", methods=["GET", "POST"])
def novo_gasto():
    if request.method == "GET":
        return render_template(
            "novo_gasto.html",
            today=date.today().isoformat(),
            success=request.args.get("salvo") == "1",
        )

    try:
        expense_date, amount, category, description = validate_expense(request.form)
    except ValueError as error:
        return render_expense_form(str(error), status=400)

    connection = None
    cursor = None

    try:
        connection = get_connection(app.config["DATABASE_PATH"])
        cursor = connection.cursor()
        cursor.execute(
            """
            INSERT INTO gastos (data, valor, categoria, descricao)
            VALUES (?, ?, ?, ?)
            """,
            (expense_date.isoformat(), str(amount), category, description),
        )
        connection.commit()
    except (sqlite3.Error, DatabaseConfigurationError):
        if connection is not None:
            connection.rollback()
        app.logger.exception("Não foi possível salvar o gasto no banco de dados.")
        return render_expense_form(
            "Banco de dados indisponível neste ambiente. Confira a configuração e tente novamente.",
            status=503,
        )
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()

    return redirect(url_for("dashboard", salvo=1))


@app.route("/gastos/<int:expense_id>/editar", methods=["GET", "POST"])
def editar_gasto(expense_id):
    connection = None
    cursor = None

    if request.method == "GET":
        try:
            connection = get_connection(app.config["DATABASE_PATH"])
            cursor = connection.cursor()
            cursor.execute(
                "SELECT id, descricao, categoria, data, valor FROM gastos WHERE id = ?",
                (expense_id,),
            )
            expense = cursor.fetchone()
        except (sqlite3.Error, DatabaseConfigurationError):
            app.logger.exception("Não foi possível carregar o gasto para edição.")
            return "Não foi possível carregar o gasto.", 503
        finally:
            if cursor is not None:
                cursor.close()
            if connection is not None:
                connection.close()

        if expense is None:
            abort(404)

        expense = expense_from_row(expense)
        expense["data"] = expense["data"].isoformat()
        return render_template(
            "novo_gasto.html",
            today=date.today().isoformat(),
            form_data=expense,
            is_edit=True,
            expense_id=expense_id,
        )

    try:
        expense_date, amount, category, description = validate_expense(request.form)
    except ValueError as error:
        return render_expense_form(
            str(error),
            status=400,
            is_edit=True,
            expense_id=expense_id,
        )

    try:
        connection = get_connection(app.config["DATABASE_PATH"])
        cursor = connection.cursor()
        cursor.execute(
            "SELECT id FROM gastos WHERE id = ?",
            (expense_id,),
        )
        if cursor.fetchone() is None:
            abort(404)

        cursor.execute(
            """
            UPDATE gastos
            SET data = ?, valor = ?, categoria = ?, descricao = ?
            WHERE id = ?
            """,
            (expense_date.isoformat(), str(amount), category, description, expense_id),
        )
        connection.commit()
    except (sqlite3.Error, DatabaseConfigurationError):
        if connection is not None:
            connection.rollback()
        app.logger.exception("Não foi possível atualizar o gasto no banco de dados.")
        return render_expense_form(
            "Banco de dados indisponível neste ambiente. Confira a configuração e tente novamente.",
            status=503,
            is_edit=True,
            expense_id=expense_id,
        )
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()

    return redirect(url_for("dashboard", atualizado=1))


@app.route("/gastos/<int:expense_id>/excluir", methods=["POST"])
def excluir_gasto(expense_id):
    connection = None
    cursor = None

    try:
        connection = get_connection(app.config["DATABASE_PATH"])
        cursor = connection.cursor()
        cursor.execute("DELETE FROM gastos WHERE id = ?", (expense_id,))

        if cursor.rowcount == 0:
            abort(404)

        connection.commit()
    except (sqlite3.Error, DatabaseConfigurationError):
        if connection is not None:
            connection.rollback()
        app.logger.exception("Não foi possível excluir o gasto do banco de dados.")
        return "Não foi possível excluir o gasto. Tente novamente.", 503
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()

    return redirect(url_for("dashboard"))


if __name__ == "__main__":
    app.run(debug=True, port=5001)
