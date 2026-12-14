import datetime
import uuid
from datetime import datetime
from enum import Enum

from db.connection import Base
from uuid import UUID
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import Uuid, DateTime, Enum as SQLAlchemyEnum

class UserRoles(str, Enum):
    TEACHER = "teacher"
    STUDENT = "student"
    ADMIN = "admin" # Сделать миграцию

class Role(Base):
    __tablename__ = 'roles'

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    roles: Mapped[UserRoles] = mapped_column(SQLAlchemyEnum(UserRoles, name="user_role"), nullable=False, default=UserRoles.STUDENT)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now())