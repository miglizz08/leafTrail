"""Copy the local SQLite account and expenses into the configured TiDB database."""

import argparse
import hashlib
import sqlite3
from pathlib import Path

from dotenv import load_dotenv

from database.connection import DatabaseConfigurationError, get_connection, uses_tidb


DEFAULT_SOURCE = Path(__file__).resolve().parents[3] / "instance" / "leaf_trail.db"
load_dotenv(DEFAULT_SOURCE.parents[1] / ".env.tidb", override=False)


def import_database(source_path, *, attach_unassigned=False):
    source_path = Path(source_path).expanduser().resolve()
    if not source_path.is_file():
        raise DatabaseConfigurationError(f"Banco SQLite de origem não encontrado: {source_path}")
    if not uses_tidb():
        raise DatabaseConfigurationError("Configure DB_HOST e as demais variáveis TiDB antes da importação.")

    local = sqlite3.connect(source_path)
    local.row_factory = sqlite3.Row
    try:
        users = local.execute(
            "SELECT id, email, nome, senha_hash FROM usuarios ORDER BY id"
        ).fetchall()
        if len(users) != 1:
            raise DatabaseConfigurationError(
                f"A cópia SQLite precisa ter exatamente uma conta; foram encontradas {len(users)}."
            )
        source_user = users[0]
        expenses = local.execute(
            """SELECT id, data, valor, categoria, descricao
               FROM gastos WHERE usuario_id = ? ORDER BY id""",
            (source_user["id"],),
        ).fetchall()
    finally:
        local.close()

    connection = get_connection()
    cursor = connection.cursor()
    source_key = hashlib.sha256(str(source_path).encode("utf-8")).hexdigest()
    imported = 0
    user_created = False
    legacy_attached = 0
    try:
        cursor.execute("SELECT id FROM usuarios WHERE LOWER(email) = ?", (source_user["email"].lower(),))
        target_user = cursor.fetchone()
        if target_user is None:
            cursor.execute(
                "INSERT INTO usuarios (email, nome, senha_hash) VALUES (?, ?, ?)",
                (source_user["email"].lower(), source_user["nome"], source_user["senha_hash"]),
            )
            user_id = cursor.lastrowid
            user_created = True
        else:
            user_id = target_user["id"]

        for expense in expenses:
            cursor.execute(
                "SELECT tidb_expense_id FROM tidb_import_ledger "
                "WHERE source_key = ? AND source_expense_id = ?",
                (source_key, expense["id"]),
            )
            if cursor.fetchone() is not None:
                continue

            cursor.execute(
                """INSERT INTO gastos (usuario_id, data, valor, categoria, descricao)
                   VALUES (?, ?, ?, ?, ?)""",
                (
                    user_id,
                    expense["data"],
                    str(expense["valor"]),
                    expense["categoria"],
                    expense["descricao"],
                ),
            )
            expense_id = cursor.lastrowid
            cursor.execute(
                """INSERT INTO tidb_import_ledger
                   (source_key, source_expense_id, tidb_expense_id)
                   VALUES (?, ?, ?)""",
                (source_key, expense["id"], expense_id),
            )
            imported += 1

        if attach_unassigned:
            cursor.execute(
                "UPDATE gastos SET usuario_id = ? WHERE usuario_id IS NULL", (user_id,)
            )
            legacy_attached = cursor.rowcount

        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        cursor.close()
        connection.close()

    return user_created, imported, legacy_attached


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument(
        "--attach-unassigned",
        action="store_true",
        help="assign existing TiDB expenses without a user to the imported account",
    )
    args = parser.parse_args()
    user_created, imported, legacy_attached = import_database(
        args.source, attach_unassigned=args.attach_unassigned
    )
    print(f"Conta criada: {'sim' if user_created else 'já existia'}")
    print(f"Gastos importados do SQLite: {imported}")
    print(f"Gastos legados associados à conta: {legacy_attached}")


if __name__ == "__main__":
    main()
