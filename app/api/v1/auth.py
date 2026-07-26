"""
Registration, login, and API key management.

Registration always creates a new Organization alongside the User — there's
no "join an existing org" flow yet (that needs an invite/admin-approval
model, which is out of scope for this milestone and would be speculative
to build before any admin UI consumes it).
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import Settings, get_settings
from app.database.session import get_db
from app.middleware.auth import Principal, get_current_principal
from app.models.user import UserRole
from app.repositories.api_key_repository import ApiKeyRepository
from app.repositories.organization_repository import OrganizationRepository
from app.repositories.user_repository import UserRepository
from app.schemas.auth import (
    ApiKeyCreateRequest,
    ApiKeyCreateResponse,
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from app.security.api_key import display_prefix, generate_api_key, hash_api_key
from app.security.jwt_handler import create_access_token
from app.security.password import hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(
    request: RegisterRequest,
    session: AsyncSession = Depends(get_db),
) -> UserResponse:
    user_repo = UserRepository(session)
    if await user_repo.get_by_email(request.email) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    org_repo = OrganizationRepository(session)
    organization = await org_repo.create(request.organization_name)

    user = await user_repo.create(
        email=request.email,
        hashed_password=hash_password(request.password),
        organization_id=organization.id,
        role=UserRole.ADMIN,  # first user in a new org administers it
    )
    await session.commit()

    return UserResponse(
        id=user.id, email=user.email, role=user.role, organization_id=user.organization_id
    )


@router.post("/login", response_model=TokenResponse)
async def login(
    request: LoginRequest,
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TokenResponse:
    user_repo = UserRepository(session)
    user = await user_repo.get_by_email(request.email)

    if user is None or not verify_password(request.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password"
        )

    token = create_access_token(
        user_id=user.id, role=user.role, organization_id=user.organization_id, settings=settings
    )
    return TokenResponse(access_token=token)


@router.post(
    "/api-keys", response_model=ApiKeyCreateResponse, status_code=status.HTTP_201_CREATED
)
async def create_api_key(
    request: ApiKeyCreateRequest,
    principal: Principal = Depends(get_current_principal),
    session: AsyncSession = Depends(get_db),
) -> ApiKeyCreateResponse:
    raw_key = generate_api_key()

    api_key_repo = ApiKeyRepository(session)
    api_key = await api_key_repo.create(
        name=request.name,
        key_hash=hash_api_key(raw_key),
        key_prefix=display_prefix(raw_key),
        user_id=principal.user_id,
        organization_id=principal.organization_id,
    )
    await session.commit()

    return ApiKeyCreateResponse(
        id=api_key.id, name=api_key.name, api_key=raw_key, key_prefix=api_key.key_prefix
    )
