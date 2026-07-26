"""
Role-based access control.

A FastAPI dependency factory (`require_role`) rather than a decorator —
this composes naturally with FastAPI's existing Depends() DI, and keeps
"who is allowed here" declared in the route signature where a reviewer
will actually look for it, rather than in a decorator above the function.
"""

from fastapi import Depends, HTTPException, status

from app.middleware.auth import Principal, get_current_principal
from app.models.user import UserRole

# Roles are ordered by privilege; admin implicitly satisfies any lower
# requirement rather than requiring every route to list every role that
# should be allowed in.
_ROLE_RANK: dict[UserRole, int] = {
    UserRole.USER: 0,
    UserRole.DEVELOPER: 1,
    UserRole.ADMIN: 2,
}


def require_role(minimum_role: UserRole):
    def dependency(principal: Principal = Depends(get_current_principal)) -> Principal:
        if _ROLE_RANK[principal.role] < _ROLE_RANK[minimum_role]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires '{minimum_role.value}' role or higher",
            )
        return principal

    return dependency
