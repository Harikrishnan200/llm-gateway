"""
Authentication dependency: accepts either a JWT Bearer token or an API key.

Both auth methods resolve to the same `Principal` shape so every downstream
dependency (RBAC, rate limiting, audit logging) works against one type
regardless of how the caller authenticated — routes never need to know
whether a JWT or an API key was used.
"""

from dataclasses import dataclass
from uuid import UUID

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import Settings, get_settings
from app.database.session import get_db
from app.models.user import UserRole
from app.repositories.api_key_repository import ApiKeyRepository
from app.repositories.user_repository import UserRepository
from app.security.api_key import hash_api_key
from app.security.jwt_handler import InvalidTokenError, decode_access_token


@dataclass(frozen=True)
class Principal:
    user_id: UUID
    role: UserRole
    organization_id: UUID
    auth_method: str  # "jwt" | "api_key"


async def get_current_principal(
    authorization: str | None = Header(default=None),
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    settings: Settings = Depends(get_settings),
    session: AsyncSession = Depends(get_db),
) -> Principal:
    if x_api_key is not None:
        return await _authenticate_api_key(x_api_key, session)

    if authorization is not None and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1]
        return _authenticate_jwt(token, settings)

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Missing credentials: provide an Authorization Bearer token or X-API-Key header",
    )


def _authenticate_jwt(token: str, settings: Settings) -> Principal:
    try:
        payload = decode_access_token(token, settings)
    except InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token"
        ) from exc

    return Principal(
        user_id=UUID(payload["sub"]),
        role=UserRole(payload["role"]),
        organization_id=UUID(payload["org"]),
        auth_method="jwt",
    )


async def _authenticate_api_key(raw_key: str, session: AsyncSession) -> Principal:
    api_key_repo = ApiKeyRepository(session)
    api_key = await api_key_repo.get_by_hash(hash_api_key(raw_key))
    if api_key is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or revoked API key"
        )

    user_repo = UserRepository(session)
    user = await user_repo.get_by_id(api_key.user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="API key owner no longer exists"
        )

    await api_key_repo.mark_used(api_key)

    return Principal(
        user_id=user.id,
        role=user.role,
        organization_id=api_key.organization_id,
        auth_method="api_key",
    )
