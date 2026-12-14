from typing import Optional
from uuid import UUID

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from db.connection import get_session
from models.users_model import User


class UserRepository:
    def __init__(self, session: AsyncSession = Depends(get_session)):
        self.db = session

    async def list(self, limit: Optional[int] = 100, start: Optional[int] = 0) -> list[User]:
        query = select(User)
        if start is not None:
            query = query.offset(start)
        if limit is not None:
            query = query.limit(limit)
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def get(self, user: User | UUID) -> User | None:
        user_id = user.id if isinstance(user, User) else user
        result = await self.db.get(User, user_id)
        if isinstance(result, User):
            return result
        return None

    async def get_by_email(self, email: str) -> User | None:
        result = await self.db.execute(select(User).where(User.email == email.lower()))
        return result.scalar_one_or_none()

    async def create(self, user: User) -> User:
        self.db.add(user)
        await self.db.commit()
        await self.db.refresh(user)
        return user

    async def update(self, user_id: UUID, updates: dict) -> User | None:
        result = await self.db.get(User, user_id)
        if not isinstance(result, User):
            return None
        user = result
        for field, value in updates.items():
            if hasattr(user, field):
                setattr(user, field, value)
        await self.db.commit()
        await self.db.refresh(user)
        return user

    async def delete(self, user: User) -> None:
        await self.db.delete(user)
        await self.db.commit()

