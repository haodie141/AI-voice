"""数据库配置"""
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from app.config import settings

# 异步引擎（主要使用）
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,  # 关闭 SQL 日志
    future=True
)

async_session = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False
)

# 同步引擎（用于口语课程模块）
sync_database_url = settings.DATABASE_URL.replace("sqlite+aiosqlite://", "sqlite:///")
sync_engine = create_engine(
    sync_database_url,
    echo=False  # 关闭 SQL 日志
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=sync_engine
)

class Base(DeclarativeBase):
    pass

async def get_db():
    async with async_session() as session:
        try:
            yield session
        finally:
            await session.close()

async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
