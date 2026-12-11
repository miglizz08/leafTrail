import sqlite3
from datetime import date
from decimal import Decimal

import pytest

import app as app_module
from app import validate_expense
from database.connection import init_db


def expense_form(**overrides):
    values = {
        "descricao": "Compras do mês",
        "valor": "123,45",
        "categoria": "alimentacao",
        "data": "2026-11-15",
    }
    values.update(overrides)
    return values


@pytest.fixture
def client(tmp_path, monkeypatch):
    database_path = tmp_path / "nested" / "expenses.db"
    init_db(database_path)
    monkeypatch.setitem(app_module.app.config, "DATABASE_PATH", str(database_path))
    monkeypatch.setitem(app_module.app.config, "TESTING", True)
    yield app_module.app.test_client()


@pytest.fixture
def database_path(client):
    return app_module.app.config["DATABASE_PATH"]


def insert_expense(database_path, expense_date, amount, category="alimentacao", description="Gasto"):
    with sqlite3.connect(database_path) as connection:
        cursor = connection.execute(
            "INSERT INTO gastos (data, valor, categoria, descricao) VALUES (?, ?, ?, ?)",
            (expense_date.isoformat(), str(amount), category, description),
        )
        return cursor.lastrowid


def test_validate_expense_parses_brazilian_currency():
    assert validate_expense(expense_form(valor="1.234,56")) == (
        date(2026, 11, 15), Decimal("1234.56"), "alimentacao", "Compras do mês"
    )


def test_validate_expense_rejects_invalid_values():
    with pytest.raises(ValueError, match="descrição"):
        validate_expense(expense_form(descricao="   "))
    for value in ("0", "-10,00", "abc", "10,999"):
        with pytest.raises(ValueError):
            validate_expense(expense_form(valor=value))
    with pytest.raises(ValueError, match="categoria"):
        validate_expense(expense_form(categoria="nao_existe"))
    with pytest.raises(ValueError, match="data"):
        validate_expense(expense_form(data="2026-02-30"))
    with pytest.raises(ValueError, match="255"):
        validate_expense(expense_form(descricao="x" * 256))


def test_dashboard_displays_database_total(client, database_path, monkeypatch):
    monkeypatch.setattr(app_module, "local_today", lambda: date(2026, 6, 30))
    insert_expense(database_path, date(2026, 6, 15), "23.50", description="Compra")

    response = client.get("/")

    assert response.status_code == 200
    assert "R$ 23,50".encode() in response.data
    assert b"1 lanÃ§amento" in response.data


def test_dashboard_api_returns_daily_expenses(client, database_path, monkeypatch):
    today = date(2026, 6, 30)
    monkeypatch.setattr(app_module, "local_today", lambda: today)
    insert_expense(database_path, today, "12.50", description="Café")

    response = client.get("/api/dashboard?period=daily")
    payload = response.get_json()

    assert response.status_code == 200
    assert payload["total"] == 12.5
    assert payload["table_mode"] == "expenses"
    assert payload["expenses"][0]["description"] == "Café"
    assert payload["chart"] == [{"label": "Alimentação", "value": 12.5}]


def test_create_expense_persists_and_updates_daily_api(client, database_path, monkeypatch):
    today = date(2026, 6, 30)
    monkeypatch.setattr(app_module, "local_today", lambda: today)

    response = client.post("/novo-gasto", data=expense_form(data=today.isoformat()))

    assert response.status_code == 302
    with sqlite3.connect(database_path) as connection:
        row = connection.execute("SELECT descricao, data, valor FROM gastos").fetchone()
    assert row == ("Compras do mês", today.isoformat(), 123.45)

    payload = client.get("/api/dashboard?period=daily").get_json()
    assert payload["total"] == 123.45
    assert payload["expense_count"] == 1
    assert payload["expenses"][0]["description"] == "Compras do mês"


def test_weekly_api_consolidates_four_weeks_and_drills_down_by_category(
    client, database_path, monkeypatch
):
    today = date(2026, 6, 30)
    monkeypatch.setattr(app_module, "local_today", lambda: today)
    insert_expense(database_path, date(2026, 6, 7), "10.00", "alimentacao", "Semana 1")
    insert_expense(database_path, date(2026, 6, 15), "20.00", "transporte", "Semana 3")
    insert_expense(database_path, date(2026, 6, 22), "30.00", "lazer", "Semana 4")
    insert_expense(database_path, date(2026, 6, 30), "5.00", "lazer", "Último dia")

    payload = client.get("/api/dashboard?period=weekly&week=4").get_json()

    assert [item["label"] for item in payload["chart"]] == [
        "Sem 1", "Sem 2", "Sem 3", "Sem 4"
    ]
    assert [item["value"] for item in payload["chart"]] == [10.0, 0.0, 20.0, 35.0]
    assert payload["total"] == 35.0
    assert payload["table_mode"] == "categories"
    assert payload["categories"] == [{"key": "lazer", "label": "Lazer", "total": 35.0}]
    assert payload["expense_count"] == 2


def test_weekly_api_rejects_week_five(client):
    response = client.get("/api/dashboard?period=weekly&week=5")
    assert response.status_code == 400


def test_dashboard_api_rejects_unknown_period(client):
    response = client.get("/api/dashboard?period=yearly")

    assert response.status_code == 400
    assert response.get_json()["error"] == "Período inválido."
