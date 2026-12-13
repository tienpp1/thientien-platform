import base64
import hashlib
import secrets
from datetime import datetime
from functools import lru_cache

import pyotp
from argon2 import PasswordHasher, Type
from argon2.exceptions import VerificationError
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import Settings

_hasher = PasswordHasher(type=Type.ID)


def hash_password(password: str, username: str) -> str:
    normalized = password.strip().casefold()
    common = (
        "password",
        "123456789",
        "qwerty",
        "matkhau",
        "mật khẩu",
        "thientien",
        "admin123",
        "abc123",
        "letmein",
        "iloveyou",
        "welcome",
    )
    if (
        not 10 <= len(password) <= 256
        or len(normalized) < 10
        or len(set(normalized)) < 5
        or normalized.startswith(common)
        or normalized == username.casefold()
    ):
        raise ValueError("Mật khẩu cần từ 10 đến 256 ký tự và không được quá phổ biến.")
    return _hasher.hash(password)


@lru_cache(maxsize=1)
def _dummy_hash() -> str:
    return _hasher.hash(secrets.token_urlsafe(32))


def verify_password(encoded: str | None, password: str) -> bool:
    try:
        return _hasher.verify(encoded or _dummy_hash(), password) and encoded is not None
    except VerificationError:
        return False


def digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def cipher(config: Settings) -> AESGCM:
    if not config.app_encryption_key:
        raise ValueError("Thiếu APP_ENCRYPTION_KEY.")
    encoded = config.app_encryption_key.get_secret_value()
    key = base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4))
    if len(key) != 32:
        raise ValueError("APP_ENCRYPTION_KEY phải là 32 byte mã hóa base64url.")
    return AESGCM(key)


def encrypt_totp(config: Settings, username: str, secret: str) -> bytes:
    nonce = secrets.token_bytes(12)
    return nonce + cipher(config).encrypt(nonce, secret.encode(), username.encode())


def verify_totp(
    config: Settings,
    username: str,
    encrypted: bytes,
    code: str,
    now: datetime,
    last_step: int | None,
) -> int | None:
    secret = cipher(config).decrypt(encrypted[:12], encrypted[12:], username.encode())
    otp = pyotp.TOTP(secret.decode())
    step = otp.timecode(now)
    if last_step is not None and step <= last_step:
        return None
    return step if otp.verify(code, for_time=now) else None
