"""The accounts database: migrations, models and repositories on SQLite."""

import sqlite3
from pathlib import Path

import pytest
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

from robodocs.storage.sql import migrate
from robodocs.storage.sql.models import AuthSession, Chat, Message, Totp, User
from robodocs.storage.sql.repositories.audit import AuditFilter, AuditRepository
from robodocs.storage.sql.repositories.chats import ChatRepository
from robodocs.storage.sql.repositories.sessions import SessionRepository, TwoFactorRepository
from robodocs.storage.sql.repositories.users import UserFilter, UserRepository
from robodocs.storage.sql.session import make_engine, make_session_factory

TABLES = {
    "users",
    "totp",
    "recovery_codes",
    "sessions",
    "audit_log",
    "chats",
    "messages",
    "ratings",
    "roles",
    "alembic_version",
}
LEGACY_SCHEMA = Path(__file__).resolve().parents[2] / "fixtures" / "legacy_accounts_schema.sql"


@pytest.fixture
def engine():
    engine = make_engine("sqlite://")
    with engine.connect() as connection:
        migrate.upgrade(connection)
    yield engine
    engine.dispose()


@pytest.fixture
def db(engine):
    with make_session_factory(engine)() as session:
        yield session


def user(db, name="ann", role="user"):
    row = User(username=name, password_hash="hash", role=role, created_at=1.0)
    return UserRepository(db).add(row)


def test_an_empty_database_gets_every_table_and_the_two_roles(engine):
    with engine.connect() as connection:
        assert set(inspect(connection).get_table_names()) >= TABLES
        roles = connection.execute(text("SELECT name FROM roles ORDER BY name")).scalars().all()
    assert roles == ["admin", "user"]


def test_the_models_match_what_the_migrations_build(engine):
    with engine.connect() as connection:
        assert migrate.schema_diff(connection) == []


def test_migrating_down_to_nothing_and_up_again_works(tmp_path):
    url = f"sqlite:///{tmp_path / 'app.db'}"
    migrate.upgrade_url(url)
    migrate.upgrade_url(url)
    engine = make_engine(url)
    with engine.connect() as connection:
        migrate.downgrade(connection, "base")
        assert set(inspect(connection).get_table_names()) == {"alembic_version"}
    engine.dispose()
    migrate.upgrade_url(url)


def test_a_database_of_the_old_sql_migrations_is_adopted_with_its_rows(tmp_path):
    path = tmp_path / "old.db"
    connection = sqlite3.connect(path)
    connection.executescript(LEGACY_SCHEMA.read_text())
    connection.close()
    migrate.upgrade_url(f"sqlite:///{path}")
    connection = sqlite3.connect(path)
    names = connection.execute("SELECT username FROM users ORDER BY id").fetchall()
    secret = connection.execute("SELECT secret FROM totp").fetchone()[0]
    revision = connection.execute("SELECT version_num FROM alembic_version").fetchone()[0]
    connection.close()
    assert names == [("root",), ("ann",)]
    assert secret == "SECRET"
    assert revision == "0003"


def test_tables_without_a_known_old_version_are_not_adopted(tmp_path):
    path = tmp_path / "odd.db"
    connection = sqlite3.connect(path)
    connection.execute("CREATE TABLE users (id INTEGER PRIMARY KEY)")
    connection.close()
    with pytest.raises(migrate.LegacySchemaError):
        migrate.upgrade_url(f"sqlite:///{path}")


def test_foreign_keys_are_enforced_for_the_role_of_a_user(db):
    with pytest.raises(IntegrityError):
        user(db, role="no-such-role")


def test_usernames_are_found_whatever_their_case(db):
    user(db, "ann")
    assert UserRepository(db).by_username("ANN").username == "ann"
    assert UserRepository(db).by_username("bob") is None


def test_deleting_a_user_deletes_their_sessions_chats_and_two_factor(db):
    ann = user(db)
    db.add(AuthSession(token_hash="t", user_id=ann.id, created=1, expires=2, last_seen=1))
    db.add(Totp(user_id=ann.id, secret="s"))
    ChatRepository(db).create(ann.id, "hello", 1.0)
    db.flush()
    UserRepository(db).delete(ann)
    assert db.query(AuthSession).count() == db.query(Totp).count() == db.query(Chat).count() == 0


@pytest.mark.xfail(
    strict=True,
    reason="migration 0003 rebuilds `users` without AUTOINCREMENT, so ids can be reused",
)
def test_ids_of_deleted_users_are_not_reused(db):
    first = user(db, "ann")
    first_id = first.id
    UserRepository(db).delete(first)
    assert user(db, "bob").id > first_id


def test_user_filters_combine_text_role_and_pending(db):
    user(db, "alice")
    user(db, "alan", role="admin")
    waiting = user(db, "alfred")
    waiting.pending = True
    repo = UserRepository(db)
    assert repo.page(UserFilter(text="al"), 0, 10)[1] == 3
    assert [u.username for u in repo.page(UserFilter(role="admin"), 0, 10)[0]] == ["alan"]
    assert [u.username for u in repo.page(UserFilter(pending=True), 0, 10)[0]] == ["alfred"]
    assert repo.pending_count() == 1


def test_ending_sessions_can_keep_one(db):
    ann = user(db)
    for token in ("a", "b"):
        SessionRepository(db).add(
            AuthSession(token_hash=token, user_id=ann.id, created=1, expires=9, last_seen=1)
        )
    assert UserRepository(db).end_sessions(ann, keep="a") == 1
    assert SessionRepository(db).get("a", "session") is not None
    assert SessionRepository(db).get("b", "session") is None


def test_a_session_is_found_only_under_its_own_kind(db):
    ann = user(db)
    SessionRepository(db).add(
        AuthSession(
            token_hash="p", user_id=ann.id, kind="pending", created=1, expires=9, last_seen=1
        )
    )
    assert SessionRepository(db).get("p", "pending") is not None
    assert SessionRepository(db).get("p", "session") is None


def test_a_session_kind_outside_the_two_known_ones_is_refused(db):
    ann = user(db)
    with pytest.raises(IntegrityError):
        SessionRepository(db).add(
            AuthSession(
                token_hash="x", user_id=ann.id, kind="other", created=1, expires=9, last_seen=1
            )
        )


def test_a_new_two_factor_secret_replaces_an_unconfirmed_one(db):
    ann = user(db)
    two_factor = TwoFactorRepository(db)
    two_factor.put_secret(ann, "first")
    two_factor.put_secret(ann, "second")
    assert two_factor.get(ann.id).secret == "second"
    assert not ann.has_two_factor


def test_a_recovery_code_works_once(db):
    ann = user(db)
    two_factor = TwoFactorRepository(db)
    two_factor.replace_recovery_codes(ann.id, ["h1", "h2"])
    assert two_factor.use_recovery_code(ann.id, "h1", now=5.0) is True
    assert two_factor.use_recovery_code(ann.id, "h1", now=6.0) is False
    assert two_factor.use_recovery_code(ann.id, "unknown", now=6.0) is False


def test_the_audit_log_lists_newest_first_and_filters_by_event_and_time(db):
    audit = AuditRepository(db)
    audit.record("login_ok", ts=1.0, user_id=1, details={"b": 2, "a": 1})
    audit.record("logout", ts=2.0, user_id=1)
    audit.record("login_ok", ts=3.0, user_id=2)
    assert [e.event for e in audit.latest(10)] == ["login_ok", "logout", "login_ok"]
    assert audit.latest(10)[-1].details == '{"a": 1, "b": 2}'
    rows, total = audit.page(AuditFilter(event="login_ok", since=2.0), 0, 10)
    assert total == 1
    assert rows[0].user_id == 2
    assert audit.last_event([1, 2], "login_ok") == {1: 1.0, 2: 3.0}


def test_chats_are_listed_by_last_update_and_only_for_their_owner(db):
    ann, bob = user(db, "ann"), user(db, "bob")
    chats = ChatRepository(db)
    old = chats.create(ann.id, "old", 1.0)
    new = chats.create(ann.id, "new", 2.0)
    chats.add_message(old, Message(role="user", content="q", created=5.0))
    assert [c.title for c in chats.all(ann.id)] == ["old", "new"]
    assert chats.get(bob.id, new.id) is None
    assert [m.content for m in chats.messages(old.id)] == ["q"]
    assert old.updated == 5.0
