"""Run the accounts migrations, and adopt a database made by the old SQL migrations."""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Connection, inspect, text

from robodocs.storage.sql.models import Base
from robodocs.storage.sql.session import make_engine

MIGRATIONS = Path(__file__).parent / "migrations"
BASELINE = "0001"
# The old SQL runner numbered its SQL files; 003 is the last one the baseline covers.
LEGACY_VERSION = 3
LEGACY_VERSION_TABLE = "schema_version"
LEGACY_COLUMNS = {
    "users": {
        "id",
        "username",
        "password_hash",
        "role",
        "disabled",
        "created_at",
        "failed_logins",
        "locked_until",
    },
    "totp": {"user_id", "secret", "enabled", "last_step"},
    "recovery_codes": {"id", "user_id", "code_hash", "used_at"},
    "sessions": {"token_hash", "user_id", "kind", "created", "expires", "last_seen", "user_agent"},
    "audit_log": {"id", "ts", "user_id", "event"},
    "chats": {"id", "user_id", "title", "created", "updated"},
    "messages": {"id", "chat_id", "role", "content", "sources_json", "created", "meta_json"},
    "ratings": {"id", "user_id", "message_id", "value", "comment"},
}


class LegacySchemaError(RuntimeError):
    pass


def include_name(name: str | None, type_: str, _parent_names: dict) -> bool:
    return not (type_ == "table" and name == LEGACY_VERSION_TABLE)


def schema_diff(connection: Connection) -> list:
    context = MigrationContext.configure(
        connection,
        opts={"compare_type": True, "compare_server_default": True, "include_name": include_name},
    )
    return compare_metadata(context, Base.metadata)


def alembic_config(url: str | None = None, connection: Connection | None = None) -> Config:
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS))
    if url is not None:
        config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    if connection is not None:
        config.attributes["connection"] = connection
    return config


@contextmanager
def migration_transaction(connection: Connection) -> Iterator[None]:
    sqlite = connection.dialect.name == "sqlite"
    if sqlite:
        connection.commit()
        _sqlite_pragma(connection, "foreign_keys = OFF")
    try:
        yield
        if sqlite:
            broken = connection.exec_driver_sql("PRAGMA foreign_key_check").fetchall()
            if broken:
                raise RuntimeError(f"migration left rows with broken foreign keys: {broken[:5]}")
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
    finally:
        if sqlite:
            _sqlite_pragma(connection, "foreign_keys = ON")


def _sqlite_pragma(connection: Connection, pragma: str) -> None:
    # Straight to the driver: inside a SQLAlchemy transaction this pragma does nothing.
    connection.connection.driver_connection.execute(f"PRAGMA {pragma}")


def current_revision(connection: Connection) -> str | None:
    return MigrationContext.configure(connection).get_current_revision()


def adopt_legacy(connection: Connection) -> bool:
    tables = set(inspect(connection).get_table_names())
    if "users" not in tables or current_revision(connection) is not None:
        return False
    if LEGACY_VERSION_TABLE not in tables:
        raise LegacySchemaError("tables exist, but neither an Alembic revision nor schema_version")
    version = connection.execute(text(f"SELECT MAX(version) FROM {LEGACY_VERSION_TABLE}")).scalar()
    if version != LEGACY_VERSION:
        raise LegacySchemaError(
            f"old schema version is {version}; open it once with the old code to reach "
            f"version {LEGACY_VERSION}, then migrate"
        )
    _check_legacy_columns(connection)
    context = MigrationContext.configure(connection)
    context.stamp(ScriptDirectory.from_config(alembic_config()), BASELINE)
    return True


def _check_legacy_columns(connection: Connection) -> None:
    inspector = inspect(connection)
    for table, expected in LEGACY_COLUMNS.items():
        if not inspector.has_table(table):
            raise LegacySchemaError(f"table {table} is missing")
        found = {column["name"] for column in inspector.get_columns(table)}
        if found != expected:
            raise LegacySchemaError(
                f"table {table} differs from the old schema: "
                f"unknown {sorted(found - expected)}, missing {sorted(expected - found)}"
            )


def upgrade(connection: Connection, revision: str = "head") -> None:
    with migration_transaction(connection):
        adopt_legacy(connection)
        command.upgrade(alembic_config(connection=connection), revision)


def downgrade(connection: Connection, revision: str) -> None:
    with migration_transaction(connection):
        command.downgrade(alembic_config(connection=connection), revision)


def upgrade_url(url: str | None = None, revision: str = "head") -> None:
    engine = make_engine(url)
    if engine.dialect.name == "sqlite" and engine.url.database not in (None, "", ":memory:"):
        Path(engine.url.database).parent.mkdir(parents=True, exist_ok=True)
    try:
        with engine.connect() as connection:
            upgrade(connection, revision)
    finally:
        engine.dispose()
