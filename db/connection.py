from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import DeclarativeBase

from config.db_config import DatabaseSettings


class Base(DeclarativeBase):
    pass


db_settings = DatabaseSettings()
URL = db_settings.async_url
engine = create_async_engine(URL, echo=db_settings.db_echo)

session_factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


async def get_session() -> AsyncGenerator[AsyncSession]:
    async with session_factory() as session:
        yield session