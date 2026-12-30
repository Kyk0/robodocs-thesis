"""Roles table, fuller audit log, one-time passwords; SQLite tables rebuilt to one shape."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# Copied, not imported from the models: a migration must not change when the models do.
NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ROLES = [
    {"name": "admin", "description": "manages accounts; must use 2FA"},
    {"name": "user", "description": "asks questions and keeps a chat history"},
]


def _canonical_tables(metadata: sa.MetaData) -> dict[str, sa.Table]:
    """Every table as it is after this revision, frozen here so later model changes do not move it."""

    def cascade_to(target: str) -> sa.ForeignKey:
        return sa.ForeignKey(target, ondelete="CASCADE")

    tables = [
        sa.Table(
            "users",
            metadata,
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("username", sa.Text(), nullable=False, unique=True),
            sa.Column("password_hash", sa.Text(), nullable=False),
            sa.Column(
                "role",
                sa.Text(),
                sa.ForeignKey("roles.name"),
                nullable=False,
                server_default=sa.text("'user'"),
            ),
            sa.Column("disabled", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("created_at", sa.Float(), nullable=False),
            sa.Column("failed_logins", sa.Integer(), nullable=False, server_default=sa.text("0")),
            sa.Column("locked_until", sa.Float(), nullable=False, server_default=sa.text("0")),
            sqlite_autoincrement=True,
        ),
        sa.Table(
            "totp",
            metadata,
            sa.Column("user_id", sa.Integer(), cascade_to("users.id"), primary_key=True),
            sa.Column("secret", sa.Text(), nullable=False),
            sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("last_step", sa.Integer(), nullable=False, server_default=sa.text("0")),
        ),
        sa.Table(
            "recovery_codes",
            metadata,
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), cascade_to("users.id"), nullable=False),
            sa.Column("code_hash", sa.Text(), nullable=False),
            sa.Column("used_at", sa.Float(), nullable=True),
        ),
        sa.Table(
            "sessions",
            metadata,
            sa.Column("token_hash", sa.Text(), primary_key=True),
            sa.Column("user_id", sa.Integer(), cascade_to("users.id"), nullable=False),
            sa.Column("kind", sa.Text(), nullable=False, server_default=sa.text("'session'")),
            sa.Column("created", sa.Float(), nullable=False),
            sa.Column("expires", sa.Float(), nullable=False),
            sa.Column("last_seen", sa.Float(), nullable=False),
            sa.Column("user_agent", sa.Text(), nullable=True),
            sa.CheckConstraint("kind IN ('session', 'pending')", name="kind"),
            sa.Index("sessions_user", "user_id"),
        ),
        sa.Table(
            "audit_log",
            metadata,
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("ts", sa.Float(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=True),
            sa.Column("event", sa.Text(), nullable=False),
            sa.Index("ix_audit_log_ts", "ts"),
            sa.Index("ix_audit_log_user_id", "user_id"),
        ),
        sa.Table(
            "chats",
            metadata,
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), cascade_to("users.id"), nullable=False),
            sa.Column("title", sa.Text(), nullable=False),
            sa.Column("created", sa.Float(), nullable=False),
            sa.Column("updated", sa.Float(), nullable=False),
            sa.Index("chats_user", "user_id"),
        ),
        sa.Table(
            "messages",
            metadata,
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("chat_id", sa.Integer(), cascade_to("chats.id"), nullable=False),
            sa.Column("role", sa.Text(), nullable=False),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("sources_json", sa.Text(), nullable=True),
            sa.Column("created", sa.Float(), nullable=False),
            sa.Column("meta_json", sa.Text(), nullable=True),
            sa.Index("messages_chat", "chat_id"),
        ),
        sa.Table(
            "ratings",
            metadata,
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), cascade_to("users.id"), nullable=False),
            sa.Column("message_id", sa.Integer(), cascade_to("messages.id"), nullable=False),
            sa.Column("value", sa.Integer(), nullable=False),
            sa.Column("comment", sa.Text(), nullable=True),
            sa.UniqueConstraint("user_id", "message_id"),
        ),
    ]
    return {table.name: table for table in tables}


def _new_user_columns() -> list[sa.Column]:
    return [
        sa.Column("must_change_password", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("password_expires_at", sa.Float(), nullable=True),
    ]


def _new_audit_columns() -> list[sa.Column]:
    return [
        sa.Column("actor_id", sa.Integer(), nullable=True),
        sa.Column("actor_name", sa.Text(), nullable=True),
        sa.Column("target_name", sa.Text(), nullable=True),
        sa.Column("details", sa.Text(), nullable=True),
    ]


def _rebuild_sqlite_tables() -> None:
    metadata = sa.MetaData(naming_convention=NAMING_CONVENTION)
    sa.Table("roles", metadata, sa.Column("name", sa.Text(), primary_key=True))
    for name, table in _canonical_tables(metadata).items():
        with op.batch_alter_table(name, recreate="always", copy_from=table) as batch:
            if name == "users":
                for column in _new_user_columns():
                    batch.add_column(column)
            if name == "audit_log":
                for column in _new_audit_columns():
                    batch.add_column(column)


def upgrade() -> None:
    roles = op.create_table(
        "roles",
        sa.Column("name", sa.Text(), primary_key=True),
        sa.Column("description", sa.String(200), nullable=False, server_default=sa.text("''")),
    )
    op.bulk_insert(roles, ROLES)

    if op.get_bind().dialect.name == "sqlite":
        _rebuild_sqlite_tables()
        return

    op.drop_constraint(op.f("ck_users_role"), "users", type_="check")
    op.create_foreign_key("fk_users_role_roles", "users", "roles", ["role"], ["name"])
    for column in _new_user_columns():
        op.add_column("users", column)
    for column in _new_audit_columns():
        op.add_column("audit_log", column)
    op.create_index("ix_audit_log_ts", "audit_log", ["ts"])
    op.create_index("ix_audit_log_user_id", "audit_log", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_audit_log_user_id", "audit_log")
    op.drop_index("ix_audit_log_ts", "audit_log")
    with op.batch_alter_table("audit_log") as batch:
        for column in reversed(_new_audit_columns()):
            batch.drop_column(column.name)
    with op.batch_alter_table("users") as batch:
        batch.drop_column("password_expires_at")
        batch.drop_column("must_change_password")
        batch.drop_constraint("fk_users_role_roles", type_="foreignkey")
        batch.create_check_constraint("role", "role IN ('admin', 'user')")
    op.drop_table("roles")
