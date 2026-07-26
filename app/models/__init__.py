"""Import every model so Base.metadata is fully populated for Alembic
autogenerate and for tests that create tables from metadata directly."""

from app.models.api_key import ApiKey
from app.models.organization import Organization
from app.models.user import User, UserRole

__all__ = ["ApiKey", "Organization", "User", "UserRole"]
