"""TOTP second factor (RFC 6238) and recovery codes."""

import base64
import binascii
import hashlib
import hmac
import os
import secrets

import pyotp
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

STEP_SECONDS = 30
WINDOW = 1
NONCE_BYTES = 12
RECOVERY_CODES = 10
ISSUER = "RoboDocs Assistant"


class SecretKeyError(ValueError):
    pass


class SecretBox:
    def __init__(self, key: str):
        try:
            raw = base64.urlsafe_b64decode(key.encode())
        except (ValueError, binascii.Error):
            raw = b""
        if len(raw) != 32:
            raise SecretKeyError("APP_SECRET_KEY must be 32 random bytes, base64url-encoded")
        self._cipher = AESGCM(raw)

    def seal(self, plaintext: str, context: str) -> str:
        nonce = os.urandom(NONCE_BYTES)
        sealed = self._cipher.encrypt(nonce, plaintext.encode(), context.encode())
        return base64.urlsafe_b64encode(nonce + sealed).decode()

    def open(self, token: str, context: str) -> str:
        try:
            raw = base64.urlsafe_b64decode(token.encode())
            return self._cipher.decrypt(
                raw[:NONCE_BYTES], raw[NONCE_BYTES:], context.encode()
            ).decode()
        except (ValueError, InvalidTag):
            raise SecretKeyError(
                "the stored secret cannot be decrypted (wrong key or changed data)"
            ) from None


def new_secret() -> str:
    return pyotp.random_base32()


def provisioning_uri(secret: str, username: str) -> str:
    return pyotp.TOTP(secret).provisioning_uri(name=username, issuer_name=ISSUER)


def matching_step(secret: str, code: str, now: float) -> int | None:
    totp, current = pyotp.TOTP(secret), int(now // STEP_SECONDS)
    found = None
    for step in range(current - WINDOW, current + WINDOW + 1):
        if hmac.compare_digest(totp.at(step * STEP_SECONDS), str(code)):
            found = step
    return found


def hash_recovery_code(code: str) -> str:
    return hashlib.sha256(code.strip().lower().encode()).hexdigest()


def new_recovery_codes(count: int = RECOVERY_CODES) -> list[str]:
    return [secrets.token_hex(5) for _ in range(count)]
