from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import UserRole
from app.repositories.api_key_repository import ApiKeyRepository
from app.repositories.organization_repository import OrganizationRepository
from app.repositories.user_repository import UserRepository
from app.security.api_key import hash_api_key


async def test_organization_create_and_lookup(db_session: AsyncSession) -> None:
    repo = OrganizationRepository(db_session)
    created = await repo.create("Acme Corp")

    by_id = await repo.get_by_id(created.id)
    by_name = await repo.get_by_name("Acme Corp")

    assert by_id is not None and by_id.id == created.id
    assert by_name is not None and by_name.id == created.id


async def test_user_create_and_lookup_by_email(db_session: AsyncSession) -> None:
    org = await OrganizationRepository(db_session).create("Acme Corp")
    user_repo = UserRepository(db_session)

    created = await user_repo.create(
        email="dev@acme.com",
        hashed_password="hashed",
        organization_id=org.id,
        role=UserRole.DEVELOPER,
    )

    found = await user_repo.get_by_email("dev@acme.com")
    assert found is not None
    assert found.id == created.id
    assert found.role == UserRole.DEVELOPER


async def test_api_key_lookup_excludes_revoked_keys(db_session: AsyncSession) -> None:
    org = await OrganizationRepository(db_session).create("Acme Corp")
    user = await UserRepository(db_session).create(
        email="dev@acme.com", hashed_password="x", organization_id=org.id, role=UserRole.USER
    )
    key_repo = ApiKeyRepository(db_session)
    key_hash = hash_api_key("gw_test-key")

    api_key = await key_repo.create(
        name="ci-key", key_hash=key_hash, key_prefix="gw_test-key"[:12],
        user_id=user.id, organization_id=org.id,
    )

    assert (await key_repo.get_by_hash(key_hash)) is not None

    await key_repo.revoke(api_key)

    assert (await key_repo.get_by_hash(key_hash)) is None
