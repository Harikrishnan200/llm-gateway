"""Organizations are the top-level tenant boundary — rate limits, quotas,
and API keys are ultimately scoped to one (see limits.yaml in a later
milestone)."""

from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Organization(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "organizations"

    name: Mapped[str] = mapped_column(unique=True, index=True)
