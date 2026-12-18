import os
import sqlite3
from pathlib import Path

try:
    import mysql.connector
except ImportError:  # SQLite-only local environments may omit the MySQL driver.
    mysql = None
else:
    mysql = mysql.connector


class DatabaseConfigurationError(RuntimeError):
    """Raised when the configured database cannot be opened or validated."""


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATABASE_PATH = PROJECT_ROOT / "instance" / "leaf_trail.db"
SQLITE_ERRORS = (sqlite3.Error,)
INTEGRITY_ERRORS = (sqlite3.IntegrityError,)
if mysql is not None:
    MYSQL_ERRORS = (mysql.Error,)
    DATABASE_ERRORS = (sqlite3.Error, mysql.Error)
    INTEGRITY_ERRORS = (sqlite3.IntegrityError, mysql.IntegrityError)
else:
    MYSQL_ERRORS = ()
    DATABASE_ERRORS = SQLITE_ERRORS


def uses_tidb():
    return bool(os.getenv("DB_HOST"))


class _TiDBCursor:
    def __init__(self, cursor):
        self._cursor = cursor

    def execute(self, query, params=None):
        self._cursor.execute(query.replace("?", "%s"), params or ())
        return self

    def fetchone(self):
        return self._cursor.fetchone()

    def fetchall(self):
        return self._cursor.fetchall()

    @property
    def rowcount(self):
        return self._cursor.rowcount

    @property
    def lastrowid(self):
        return self._cursor.lastrowid

    def close(self):
        self._cursor.close()


class _TiDBConnection:
    def __init__(self, connection):
        self._connection = connection

    def cursor(self):
        return _TiDBCursor(self._connection.cursor(dictionary=True, buffered=True))

    def execute(self, query, params=None):
        cursor = self.cursor()
        return cursor.execute(query, params)

    def commit(self):
        self._connection.commit()

    def rollback(self):
        self._connection.rollback()

    def close(self):
        self._connection.close()


def get_database_path():
    configured_path = os.getenv("DATABASE_PATH")
    path = Path(configured_path).expanduser() if configured_path else DEFAULT_DATABASE_PATH
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    return path.resolve()


def _get_tidb_connection():
    if mysql is None:
        raise DatabaseConfigurationError("O driver MySQL não está instalado.")

    required_settings = ("DB_HOST", "DB_NAME", "DB_USER", "DB_PASSWORD")
    missing_settings = [name for name in required_settings if not os.getenv(name)]
    if missing_settings:
        raise DatabaseConfigurationError(
            "Configuração TiDB ausente: " + ", ".join(missing_settings)
        )

    options = {
        "host": os.environ["DB_HOST"],
        "port": int(os.getenv("DB_PORT", "4000")),
        "database": os.environ["DB_NAME"],
        "user": os.environ["DB_USER"],
        "password": os.environ["DB_PASSWORD"],
        "use_pure": True,
        "connection_timeout": 10,
        "ssl_verify_cert": True,
        "ssl_verify_identity": True,
    }
    configured_ca = os.getenv("DB_SSL_CA")
    ssl_ca = Path(configured_ca) if configured_ca else None
    if ssl_ca and ssl_ca.is_file():
        options["ssl_ca"] = str(ssl_ca)
    elif configured_ca:
        raise DatabaseConfigurationError(
            "Certificado CA do TiDB não encontrado; informe um caminho PEM válido em DB_SSL_CA."
        )
    else:
        options["ssl_verify_cert"] = False
        options["ssl_verify_identity"] = False

    try:
        return _TiDBConnection(mysql.connect(**options))
    except (*MYSQL_ERRORS, OSError, ValueError) as error:
        raise DatabaseConfigurationError("Não foi possível conectar ao TiDB.") from error


def get_connection(database_path=None):
    """Open TiDB in production or SQLite for local development and tests."""
    if database_path is None and uses_tidb():
        return _get_tidb_connection()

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


def _validate_tidb_schema():
    connection = get_connection()
    try:
        cursor = connection.cursor()
        try:
            cursor.execute("SHOW COLUMNS FROM usuarios")
            user_columns = {row["Field"] for row in cursor.fetchall()}
            cursor.execute("SHOW COLUMNS FROM gastos")
            expense_columns = {row["Field"] for row in cursor.fetchall()}
        finally:
            cursor.close()
    except (*MYSQL_ERRORS, DatabaseConfigurationError) as error:
        raise DatabaseConfigurationError(
            "O schema TiDB ainda não está pronto. Aplique database/migrations/tidb/001_add_users.sql."
        ) from error
    finally:
        connection.close()

    required_user_columns = {"id", "email", "nome", "senha_hash", "token_reset_hash", "token_reset_expira_em"}
    required_expense_columns = {"id", "usuario_id", "data", "valor", "categoria", "descricao"}
    if not required_user_columns.issubset(user_columns) or not required_expense_columns.issubset(expense_columns):
        raise DatabaseConfigurationError(
            "O schema TiDB está incompleto. Aplique database/migrations/tidb/001_add_users.sql."
        )


def init_db(database_path=None):
    """Initialize SQLite locally or validate the manually migrated TiDB schema."""
    if database_path is None and uses_tidb():
        _validate_tidb_schema()
        return None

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
