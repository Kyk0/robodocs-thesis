"""Engine and session factory for the accounts database."""

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import Connection, Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from robodocs.server.common.exceptions import AccountError


def database_url() -> str:
    from robodocs.config import get_settings

    return get_settings().paths.accounts_url


def _sqlite_connect(foreign_keys: bool):
    def on_connect(dbapi_connection, _record) -> None:
        # Let SQLAlchemy, not the sqlite3 module, decide when a transaction starts.
        dbapi_connection.isolation_level = None
        if foreign_keys:
            dbapi_connection.execute("PRAGMA foreign_keys = ON")

    return on_connect


def _sqlite_begin(connection: Connection) -> None:
    # Take the write lock at BEGIN, so two admin changes cannot both pass a check-then-write.
    connection.exec_driver_sql("BEGIN IMMEDIATE")


def make_engine(url: str | None = None, *, foreign_keys: bool = True, **kwargs) -> Engine:
    url = url or database_url()
    in_memory = url == "sqlite://" or (url.startswith("sqlite") and ":memory:" in url)
    if in_memory:
        kwargs.setdefault("poolclass", StaticPool)
    if url.startswith("sqlite"):
        kwargs.setdefault("connect_args", {"check_same_thread": False})
    engine = create_engine(url, **kwargs)
    if engine.dialect.name == "sqlite":
        event.listen(engine, "connect", _sqlite_connect(foreign_keys))
        event.listen(engine, "begin", _sqlite_begin)
    return engine


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(engine, expire_on_commit=False)


@contextmanager
def session_scope(factory: sessionmaker[Session]) -> Iterator[Session]:
    with factory() as session:
        session.begin()
        try:
            yield session
        except AccountError:
            session.commit()
            raise
        except BaseException:
            session.rollback()
            raise
        session.commit()
