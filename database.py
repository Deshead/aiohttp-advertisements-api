from __future__ import annotations

import os
from collections.abc import AsyncIterator

from aiohttp import web
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from models import Base


ENGINE_KEY = web.AppKey("database_engine", AsyncEngine)
SESSION_FACTORY_KEY = web.AppKey(
    "database_session_factory",
    async_sessionmaker[AsyncSession],
)

DEFAULT_DATABASE_URL = "sqlite+aiosqlite:///./advertisements.db"


def normalize_database_url(url: str) -> str:
    """Accept a synchronous SQLite URL and convert it for aiosqlite."""
    if url.startswith("sqlite://") and not url.startswith(
        "sqlite+aiosqlite://",
    ):
        return url.replace("sqlite://", "sqlite+aiosqlite://", 1)
    return url


async def database_context(app: web.Application) -> AsyncIterator[None]:
    """Create tables on startup and dispose the engine on shutdown."""
    engine = app[ENGINE_KEY]

    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

        yield
    finally:
        await engine.dispose()


def setup_database(
    app: web.Application,
    database_url: str | None = None,
) -> None:
    url = normalize_database_url(
        database_url or os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL),
    )
    engine = create_async_engine(url)

    app[ENGINE_KEY] = engine
    app[SESSION_FACTORY_KEY] = async_sessionmaker(
        engine,
        expire_on_commit=False,
    )
    app.cleanup_ctx.append(database_context)
