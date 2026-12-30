"""Queries for sign-in sessions and the second factor."""

from collections.abc import Sequence

from sqlalchemy import delete, update
from sqlalchemy.orm import Session

from robodocs.storage.sql.models import AuthSession, RecoveryCode, Totp, User


class SessionRepository:
    def __init__(self, session: Session):
        self.session = session

    def add(self, row: AuthSession) -> None:
        self.session.add(row)
        self.session.flush()

    def get(self, token_hash: str, kind: str) -> AuthSession | None:
        row = self.session.get(AuthSession, token_hash)
        return row if row is not None and row.kind == kind else None

    def remove(self, row: AuthSession) -> None:
        self.session.delete(row)
        self.session.flush()


class TwoFactorRepository:
    def __init__(self, session: Session):
        self.session = session

    def get(self, user_id: int) -> Totp | None:
        return self.session.get(Totp, user_id)

    def put_secret(self, user: User, sealed_secret: str) -> None:
        self.session.execute(delete(Totp).where(Totp.user_id == user.id))
        self.session.add(Totp(user_id=user.id, secret=sealed_secret, enabled=False, last_step=0))
        self.session.flush()
        self.session.expire(user, ["totp"])

    def replace_recovery_codes(self, user_id: int, hashes: Sequence[str]) -> None:
        self.session.execute(delete(RecoveryCode).where(RecoveryCode.user_id == user_id))
        self.session.add_all(RecoveryCode(user_id=user_id, code_hash=h) for h in hashes)
        self.session.flush()

    def use_recovery_code(self, user_id: int, code_hash: str, now: float) -> bool:
        result = self.session.execute(
            update(RecoveryCode)
            .where(
                RecoveryCode.user_id == user_id,
                RecoveryCode.code_hash == code_hash,
                RecoveryCode.used_at.is_(None),
            )
            .values(used_at=now)
        )
        return result.rowcount == 1
