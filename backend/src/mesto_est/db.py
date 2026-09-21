from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy import MetaData
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.pool import NullPool

from mesto_est.settings import Settings


class Base(DeclarativeBase):
    """Shared registry. Import mesto_est.models to register all domain tables."""

    metadata = MetaData(
        naming_convention={
            "pk": "pk_%(table_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "ix": "ix_%(table_name)s_%(column_0_name)s",
        }
    )


class Database:
    def __init__(self, settings: Settings, *, pooled: bool = True) -> None:
        pool_options = (
            {"pool_timeout": settings.db_pool_timeout_seconds}
            if pooled
            else {"poolclass": NullPool}
        )
        self.engine = create_async_engine(
            settings.database_url.get_secret_value(),
            isolation_level="READ COMMITTED",
            echo=False,
            hide_parameters=True,
            pool_pre_ping=True,
            connect_args={
                "timeout": settings.db_connect_timeout_seconds,
                "server_settings": {
                    "timezone": "UTC",
                    "statement_timeout": str(settings.db_statement_timeout_ms),
                },
            },
            **pool_options,
        )
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)

    @asynccontextmanager
    async def session(self) -> AsyncIterator[AsyncSession]:
        """New session per task; closing rolls back any uncommitted transaction."""
        async with self.sessions() as session:
            yield session

    @asynccontextmanager
    async def transaction(self) -> AsyncIterator[AsyncSession]:
        """The caller owns this atomic boundary; no implicit commits in repositories."""
        async with self.sessions.begin() as session:
            yield session

    async def close(self) -> None:
        await self.engine.dispose()
