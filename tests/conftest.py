"""
Shared test fixtures for DB-backed tests.

Uses an in-memory SQLite engine rather than requiring a real Postgres
instance for the test suite to run — fast, no external dependency for CI,
and the portable GUID type (app/database/types.py) exists specifically so
the same models work against both. Integration tests that need real
Postgres-only behavior (if any ever do) should be marked and skipped here.
"""

from collections.abc import AsyncIterator

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database.base import Base
from app.database.session import get_db
from app.main import create_app
from app.models import ApiKey, Organization, User  # noqa: F401 — populates Base.metadata


@pytest.fixture
async def db_session() -> AsyncIterator[AsyncSession]:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(bind=engine, expire_on_commit=False)
    async with session_factory() as session:
        yield session

    await engine.dispose()


@pytest.fixture
def app_instance(db_session: AsyncSession) -> FastAPI:
    """The raw FastAPI app, exposed separately from `client` so individual
    tests can add their own dependency_overrides (e.g. get_routing_service)
    before issuing requests through the same instance `client` wraps."""
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db_session
    return app


@pytest.fixture
async def client(app_instance: FastAPI) -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=app_instance)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
