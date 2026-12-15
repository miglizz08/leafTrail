import sqlite3

from database.connection import _TiDBCursor, init_db
from database.migrations.tidb import import_local_sqlite


class FakeMySQLCursor:
    def execute(self, query, params):
        self.query = query
        self.params = params

    def fetchone(self):
        return {"id": 7}


def test_tidb_cursor_translates_sqlite_placeholders():
    raw_cursor = FakeMySQLCursor()
    cursor = _TiDBCursor(raw_cursor)

    result = cursor.execute(
        "SELECT id FROM gastos WHERE usuario_id = ? AND data = ?", (7, "2026-12-15")
    )

    assert result is cursor
    assert raw_cursor.query == "SELECT id FROM gastos WHERE usuario_id = %s AND data = %s"
    assert raw_cursor.params == (7, "2026-12-15")
    assert cursor.fetchone() == {"id": 7}


def test_local_sqlite_import_is_repeatable_and_keeps_legacy_rows_unassigned(
    tmp_path, monkeypatch
):
    source = tmp_path / "source.db"
    target = tmp_path / "target.db"
    init_db(source)
    init_db(target)

    with sqlite3.connect(source) as connection:
        connection.execute(
            "INSERT INTO usuarios (email, nome, senha_hash) VALUES (?, ?, ?)",
            ("user@example.com", "User", "stored-hash"),
        )
        connection.execute(
            "INSERT INTO gastos (usuario_id, data, valor, categoria, descricao) "
            "VALUES (1, '2026-12-11', 12.50, 'alimentacao', 'Local')"
        )
    with sqlite3.connect(target) as connection:
        connection.execute(
            "INSERT INTO gastos (data, valor, categoria, descricao) "
            "VALUES ('2026-11-19', 8.00, 'lazer', 'Legado')"
        )
        connection.execute(
            "CREATE TABLE tidb_import_ledger (source_key TEXT, source_expense_id INTEGER, "
            "tidb_expense_id INTEGER, PRIMARY KEY (source_key, source_expense_id))"
        )

    def connect_target():
        connection = sqlite3.connect(target)
        connection.row_factory = sqlite3.Row
        return connection

    monkeypatch.setattr(import_local_sqlite, "uses_tidb", lambda: True)
    monkeypatch.setattr(import_local_sqlite, "get_connection", connect_target)

    assert import_local_sqlite.import_database(source) == (True, 1, 0)
    assert import_local_sqlite.import_database(source) == (False, 0, 0)

    with sqlite3.connect(target) as connection:
        assert connection.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0] == 1
        assert connection.execute("SELECT COUNT(*) FROM gastos").fetchone()[0] == 2
        assert connection.execute(
            "SELECT COUNT(*) FROM gastos WHERE usuario_id IS NULL"
        ).fetchone()[0] == 1

    assert import_local_sqlite.import_database(source, attach_unassigned=True) == (
        False,
        0,
        1,
    )
