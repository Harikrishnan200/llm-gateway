import uuid

import pytest

from app.config.settings import Settings
from app.models.user import UserRole
from app.security.jwt_handler import InvalidTokenError, create_access_token, decode_access_token

SETTINGS = Settings(jwt_secret_key="test-secret", jwt_access_token_expire_minutes=30)


def test_round_trips_user_id_role_and_org() -> None:
    user_id = uuid.uuid4()
    org_id = uuid.uuid4()

    token = create_access_token(
        user_id=user_id, role=UserRole.DEVELOPER, organization_id=org_id, settings=SETTINGS
    )
    payload = decode_access_token(token, SETTINGS)

    assert payload["sub"] == str(user_id)
    assert payload["role"] == "developer"
    assert payload["org"] == str(org_id)


def test_rejects_token_signed_with_a_different_secret() -> None:
    token = create_access_token(
        user_id=uuid.uuid4(),
        role=UserRole.USER,
        organization_id=uuid.uuid4(),
        settings=SETTINGS,
    )
    other_settings = Settings(jwt_secret_key="different-secret")

    with pytest.raises(InvalidTokenError):
        decode_access_token(token, other_settings)


def test_rejects_garbage_token() -> None:
    with pytest.raises(InvalidTokenError):
        decode_access_token("not-a-real-token", SETTINGS)
