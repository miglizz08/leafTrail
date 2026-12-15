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


def get_connection(database_path=None):
    """Open a connection to the already initialized SQLite database."""
    try:
        connection = sqlite3.connect(database_path or get_database_path())
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection
    except (OSError, sqlite3.Error) as error:
        raise DatabaseConfigurationError("Não foi possível abrir o banco SQLite.") from error


def validate_database_storage(database_path):
    require_persistent_storage = os.getenv("REQUIRE_PERSISTENT_DATABASE", "").lower() in {
        "1", "true", "yes"
    }
    if not require_persistent_storage:
        return

    mount_path = Path(os.getenv("PERSISTENT_DATA_DIR", "/var/data")).expanduser().resolve()
    database_path = Path(database_path).expanduser().resolve()
    if database_path == mount_path or mount_path not in database_path.parents:
        raise DatabaseConfigurationError(
            f"DATABASE_PATH precisa ficar dentro do disco persistente {mount_path}."
        )
    if not mount_path.is_mount():
        raise DatabaseConfigurationError(
            f"O disco persistente {mount_path} não está montado; o app não vai criar um banco temporário."
        )


def init_db(database_path=None):
    """Create and validate the SQLite schema during application startup."""
    path = Path(database_path or get_database_path()).expanduser().resolve()
    validate_database_storage(path)
    try:
        os.makedirs(path.parent, exist_ok=True)
        schema_path = Path(__file__).with_name("schema.sql")
        connection = sqlite3.connect(path)
        connection.row_factory = sqlite3.Row
        try:
            connection.executescript(schema_path.read_text(encoding="utf-8"))
            expense_columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(gastos)")
            }
            if "usuario_id" not in expense_columns:
                connection.execute(
                    "ALTER TABLE gastos ADD COLUMN usuario_id INTEGER REFERENCES usuarios(id) ON DELETE CASCADE"
                )
                connection.commit()
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_gastos_usuario_data ON gastos(usuario_id, data DESC, id DESC)"
            )
            connection.commit()
            required_columns = {"id", "data", "valor", "categoria", "descricao"}
            actual_columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(gastos)")
            }
            required_user_columns = {"id", "email", "senha_hash"}
            actual_user_columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(usuarios)")
            }
            if not required_user_columns.issubset(actual_user_columns):
                raise DatabaseConfigurationError("Invalid usuarios schema.")
            if not required_columns.issubset(actual_columns):
                raise DatabaseConfigurationError("A tabela gastos está com estrutura inválida.")
        finally:
            connection.close()
    except (OSError, sqlite3.Error) as error:
        raise DatabaseConfigurationError("Não foi possível inicializar o banco SQLite.") from error
    return path
