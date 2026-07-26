"""
Password hashing via bcrypt directly (not passlib — passlib's CryptContext
runs an internal self-test on import that's broken against bcrypt>=4.1 and
the project is no longer actively maintained). Bcrypt's built-in
per-password salt is exactly what user passwords need (unlike API keys —
see api_key.py for why that uses a different scheme).

Bcrypt only uses the first 72 bytes of its input; passwords are truncated
to that length before hashing so verification with a longer password isn't
silently mismatched later if the truncation point changes.
"""

import bcrypt

_MAX_PASSWORD_BYTES = 72


def _truncate(password: str) -> bytes:
    return password.encode("utf-8")[:_MAX_PASSWORD_BYTES]


def hash_password(plain_password: str) -> str:
    hashed = bcrypt.hashpw(_truncate(plain_password), bcrypt.gensalt())
    return hashed.decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(_truncate(plain_password), hashed_password.encode("utf-8"))
