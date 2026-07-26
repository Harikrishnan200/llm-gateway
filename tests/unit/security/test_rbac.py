import uuid

import pytest
from fastapi import HTTPException

from app.middleware.auth import Principal
from app.models.user import UserRole
from app.security.rbac import require_role


def make_principal(role: UserRole) -> Principal:
    return Principal(
        user_id=uuid.uuid4(), role=role, organization_id=uuid.uuid4(), auth_method="jwt"
    )


def test_admin_satisfies_admin_requirement() -> None:
    dependency = require_role(UserRole.ADMIN)
    principal = make_principal(UserRole.ADMIN)

    assert dependency(principal=principal) is principal


def test_admin_satisfies_lower_requirements_too() -> None:
    dependency = require_role(UserRole.USER)
    principal = make_principal(UserRole.ADMIN)

    assert dependency(principal=principal) is principal


def test_user_rejected_from_admin_requirement() -> None:
    dependency = require_role(UserRole.ADMIN)
    principal = make_principal(UserRole.USER)

    with pytest.raises(HTTPException) as exc_info:
        dependency(principal=principal)

    assert exc_info.value.status_code == 403


def test_developer_rejected_from_admin_requirement() -> None:
    dependency = require_role(UserRole.ADMIN)
    principal = make_principal(UserRole.DEVELOPER)

    with pytest.raises(HTTPException):
        dependency(principal=principal)
