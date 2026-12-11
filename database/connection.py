import os
import sqlite3
from pathlib import Path


class DatabaseConfigurationError(RuntimeError):
    """Raised when the SQLite database cannot be initialized."""


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATABASE_PATH = PROJECT_ROOT / "instance" / "leaf_trail.db"


def get_database_path():
    configured_path = os.getenv("DATABASE_PATH")
    path = Path(configured_path).expanduser() if configured_path else DEFAULT_DATABASE_PATH
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    return path.resolve()


def get_connection():
    """Open the persistent SQLite database, creating its directory and schema."""
    database_path = get_database_path()
    try:
        os.makedirs(database_path.parent, exist_ok=True)
        connection = sqlite3.connect(database_path, detect_types=sqlite3.PARSE_DECLTYPES)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute(
            """CREATE TABLE IF NOT EXISTS gastos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                data DATE NOT NULL,
                valor NUMERIC NOT NULL CHECK (valor > 0),
                categoria TEXT NOT NULL CHECK (categoria IN (
                    'alimentacao', 'transporte', 'lazer',
                    'contas_assinaturas', 'outros'
                )),
                descricao TEXT CHECK (descricao IS NULL OR length(descricao) <= 255)
            )"""
        )
        connection.commit()
        return connection
    except (OSError, sqlite3.Error) as error:
        raise DatabaseConfigurationError("Não foi possível abrir o banco SQLite.") from error


def init_db(database_path=None):
    """Create and validate the SQLite schema during application startup."""
    path = Path(database_path or get_database_path()).expanduser().resolve()
    try:
        os.makedirs(path.parent, exist_ok=True)
        schema_path = Path(__file__).with_name("schema.sql")
        connection = sqlite3.connect(path)
        connection.row_factory = sqlite3.Row
        try:
            connection.executescript(schema_path.read_text(encoding="utf-8"))
            required_columns = {"id", "data", "valor", "categoria", "descricao"}
            actual_columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(gastos)")
            }
            if not required_columns.issubset(actual_columns):
                raise DatabaseConfigurationError("A tabela gastos está com estrutura inválida.")
        finally:
            connection.close()
    except (OSError, sqlite3.Error) as error:
        raise DatabaseConfigurationError("Não foi possível inicializar o banco SQLite.") from error
    return path
