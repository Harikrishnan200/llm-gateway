"""
User accounts and roles.

Role is a plain str-enum stored as a column (not a separate permissions
table) — three fixed roles (admin/developer/user) is a closed, small set;
a full RBAC permissions table would be solving a problem this system
doesn't have yet. app/security/rbac.py is where role -> allowed-action
checks live.
"""

import uuid
from enum import StrEnum

from sqlalchemy import Enum, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.database.types import GUID


class UserRole(StrEnum):
    ADMIN = "admin"
    DEVELOPER = "developer"
    USER = "user"


class User(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(unique=True, index=True)
    hashed_password: Mapped[str]
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, native_enum=False), default=UserRole.USER
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("organizations.id"))
