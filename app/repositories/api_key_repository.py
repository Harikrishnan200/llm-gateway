from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.api_key import ApiKey


class ApiKeyRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self, *, name: str, key_hash: str, key_prefix: str, user_id: UUID, organization_id: UUID
    ) -> ApiKey:
        api_key = ApiKey(
            name=name,
            key_hash=key_hash,
            key_prefix=key_prefix,
            user_id=user_id,
            organization_id=organization_id,
        )
        self._session.add(api_key)
        await self._session.flush()
        return api_key

    async def get_by_hash(self, key_hash: str) -> ApiKey | None:
        """Only returns non-revoked keys — a revoked key hashing to a match
        should authenticate as if it doesn't exist, not as a valid-but-blocked key."""
        result = await self._session.execute(
            select(ApiKey).where(ApiKey.key_hash == key_hash, ApiKey.revoked_at.is_(None))
        )
        return result.scalar_one_or_none()

    async def revoke(self, api_key: ApiKey) -> None:
        api_key.revoked_at = datetime.now(UTC)
        await self._session.flush()

    async def mark_used(self, api_key: ApiKey) -> None:
        api_key.last_used_at = datetime.now(UTC)
        await self._session.flush()
