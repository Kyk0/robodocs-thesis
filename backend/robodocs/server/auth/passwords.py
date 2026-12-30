"""Password hashing with Argon2id (the argon2-cffi defaults, RFC 9106 low-memory profile)."""

from functools import cached_property

import argon2

DEFAULT_MIN_LENGTH = 12


class PasswordPolicyError(ValueError):
    pass


class PasswordHasher:
    def __init__(
        self, min_length: int = DEFAULT_MIN_LENGTH, hasher: argon2.PasswordHasher | None = None
    ):
        self.min_length = min_length
        self._hasher = hasher or argon2.PasswordHasher()

    @cached_property
    def _dummy_hash(self) -> str:
        return self._hasher.hash("dummy password for unknown users")

    def hash(self, password: str) -> str:
        if len(password) < self.min_length:
            raise PasswordPolicyError(f"password must be at least {self.min_length} characters")
        return self._hasher.hash(password)

    def verify(self, password_hash: str, password: str) -> bool:
        try:
            return self._hasher.verify(password_hash, password)
        except (argon2.exceptions.VerificationError, argon2.exceptions.InvalidHashError):
            return False

    def burn_time(self, password: str) -> None:
        """Spend the time of one check, so an unknown username takes as long as a wrong password."""
        self.verify(self._dummy_hash, password)
