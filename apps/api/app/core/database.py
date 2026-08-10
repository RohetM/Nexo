from typing import AsyncGenerator, Callable
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from app.core.config import settings
from app.core.logging import logger

connect_args = {}
if settings.DATABASE_URL.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,
    future=True,
    connect_args=connect_args,
)

async_session_maker = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)

# Allow test overrides for background tasks
_custom_session_factory = None

def set_custom_session_factory(factory: Callable[[], AsyncSession]):
    global _custom_session_factory
    _custom_session_factory = factory

def get_session_context():
    if _custom_session_factory is not None:
        return _custom_session_factory()
    return async_session_maker()

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with get_session_context() as session:
        try:
            yield session
        except Exception as e:
            await session.rollback()
            logger.error(f"Database session error: {e}", exc_info=True)
            raise
        finally:
            await session.close()
