"""Queries for users and roles."""

from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session, selectinload

from robodocs.storage.sql.models import ADMIN, AuthSession, RecoveryCode, Role, Totp, User


@dataclass(frozen=True)
class UserFilter:
    text: str = ""
    role: str | None = None
    disabled: bool | None = None
    pending: bool | None = None


class UserRepository:
    def __init__(self, session: Session):
        self.session = session

    def get(self, user_id: int) -> User | None:
        return self.session.get(User, user_id)

    def by_username(self, username: str) -> User | None:
        """Case-insensitive: new names are stored lower-case, old ones may not be."""
        return self.session.scalar(
            select(User).where(func.lower(User.username) == username.lower())
        )

    def pending_count(self) -> int:
        return self.session.scalar(select(func.count()).where(User.pending)) or 0

    def all(self) -> Sequence[User]:
        return self.session.scalars(
            select(User).options(selectinload(User.totp)).order_by(User.id)
        ).all()

    def add(self, user: User) -> User:
        self.session.add(user)
        self.session.flush()
        return user

    def delete(self, user: User) -> None:
        self.session.delete(user)
        self.session.flush()

    def role_exists(self, name: str) -> bool:
        return self.session.get(Role, name) is not None

    def any_admin(self) -> bool:
        return self.session.scalar(select(User.id).where(User.role == ADMIN).limit(1)) is not None

    def lock_admins_and(self, user_id: int) -> dict[int, User]:
        rows = self.session.scalars(
            select(User)
            .where(or_(User.role == ADMIN, User.id == user_id))
            .order_by(User.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        ).all()
        users = {user.id: user for user in rows}
        for user in rows:
            self.session.refresh(user, attribute_names=["totp"])
        return users

    def remove_two_factor(self, user: User) -> None:
        self.session.execute(delete(Totp).where(Totp.user_id == user.id))
        self.session.execute(delete(RecoveryCode).where(RecoveryCode.user_id == user.id))
        self.session.expire(user, ["totp", "recovery_codes"])

    def end_sessions(self, user: User, keep: str | None = None) -> int:
        query = delete(AuthSession).where(AuthSession.user_id == user.id)
        if keep is not None:
            query = query.where(AuthSession.token_hash != keep)
        result = self.session.execute(query)
        self.session.expire(user, ["sessions"])
        return result.rowcount

    def page(self, filters: UserFilter, offset: int, limit: int) -> tuple[Sequence[User], int]:
        query = select(User)
        if filters.text:
            query = query.where(User.username.contains(filters.text.lower(), autoescape=True))
        if filters.role is not None:
            query = query.where(User.role == filters.role)
        if filters.disabled is not None:
            query = query.where(User.disabled == filters.disabled)
        if filters.pending is not None:
            query = query.where(User.pending == filters.pending)
        total = self.session.scalar(select(func.count()).select_from(query.subquery()))
        rows = self.session.scalars(
            query.options(selectinload(User.totp)).order_by(User.id).offset(offset).limit(limit)
        ).all()
        return rows, total or 0

    def active_sessions(self, user_ids: Sequence[int], now: float) -> dict[int, int]:
        if not user_ids:
            return {}
        rows = self.session.execute(
            select(AuthSession.user_id, func.count())
            .where(
                AuthSession.user_id.in_(user_ids),
                AuthSession.kind == "session",
                AuthSession.expires > now,
            )
            .group_by(AuthSession.user_id)
        ).all()
        return dict(rows)
