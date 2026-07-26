"""
JWT access token creation/verification.

Deliberately minimal: one access token, no refresh token flow. This system
also supports API keys for long-lived programmatic access (see
security/api_key.py) — refresh tokens exist to solve "keep a browser
session alive without re-prompting for a password," which isn't a
requirement here, so adding one would be speculative scope.
"""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from jose import JWTError, jwt

from app.config.settings import Settings
from app.models.user import UserRole


class InvalidTokenError(Exception):
    pass


def create_access_token(
    *, user_id: UUID, role: UserRole, organization_id: UUID, settings: Settings
) -> str:
    expire = datetime.now(UTC) + timedelta(minutes=settings.jwt_access_token_expire_minutes)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "role": role.value,
        "org": str(organization_id),
        "exp": expire,
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str, settings: Settings) -> dict[str, Any]:
    try:
        return jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
    except JWTError as exc:
        raise InvalidTokenError(str(exc)) from exc
