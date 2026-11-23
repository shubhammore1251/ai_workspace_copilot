import hashlib
import hmac
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import settings


_password_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return _password_hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _password_hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def password_needs_rehash(password_hash: str) -> bool:
    return _password_hasher.check_needs_rehash(password_hash)


def generate_session_token() -> str:
    return secrets.token_urlsafe(32)


def hash_session_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def generate_csrf_token(session_token: str) -> str:
    return hmac.new(
        settings.csrf_secret_key.encode("utf-8"),
        session_token.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def verify_csrf_token(session_token: str, supplied_token: str) -> bool:
    expected = generate_csrf_token(session_token)
    return hmac.compare_digest(expected, supplied_token)


# RFC 6238 TOTP helpers for administrator MFA.
import base64
import hashlib
import struct
import time
from cryptography.fernet import Fernet, InvalidToken


def _mfa_fernet() -> Fernet:
    encryption_key = settings.admin_mfa_encryption_key or settings.csrf_secret_key
    key_material = hashlib.sha256(encryption_key.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(key_material))


def encrypt_admin_mfa_secret(secret: str) -> str:
    return _mfa_fernet().encrypt(secret.encode("utf-8")).decode("ascii")


def decrypt_admin_mfa_secret(encrypted: str) -> str:
    try:
        return _mfa_fernet().decrypt(encrypted.encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError, UnicodeDecodeError) as exc:
        raise ValueError("Unable to decrypt administrator MFA secret") from exc


def generate_totp_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def generate_totp_code(secret: str, timestamp: int | None = None) -> str:
    counter = int((timestamp if timestamp is not None else time.time()) // 30)
    padded = secret + "=" * ((8 - len(secret) % 8) % 8)
    key = base64.b32decode(padded, casefold=True)
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    number = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return f"{number % 1_000_000:06d}"


def verify_totp_code(secret: str, supplied: str, timestamp: int | None = None) -> bool:
    if not supplied.isdigit() or len(supplied) != 6:
        return False
    now = timestamp if timestamp is not None else int(time.time())
    return any(
        hmac.compare_digest(generate_totp_code(secret, now + offset * 30), supplied)
        for offset in (-1, 0, 1)
    )
