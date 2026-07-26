"""
Async engine + session factory.

`get_db` is a FastAPI dependency, not a module-level session — this keeps
one session per request (SQLAlchemy's AsyncSession is not safe to share
across concurrent requests) and guarantees it's closed even if the request
handler raises.
"""

from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config.settings import get_settings

settings = get_settings()

engine = create_async_engine(settings.database_url, echo=settings.debug, future=True)

AsyncSessionLocal = async_sessionmaker(bind=engine, expire_on_commit=False, autoflush=False)


async def get_db() -> AsyncIterator[AsyncSession]:
    async with AsyncSessionLocal() as session:
        yield session
