import uuid
from enum import Enum

from db.connection import Base
from uuid import UUID
from sqlalchemy.orm import mapped_column, Mapped
from sqlalchemy import Uuid, String, ForeignKey, Enum as SQLAlchemyEnum


class Knowledge(str, Enum):

    Advanced = "Advanced"
    Intermediate = "Intermediate"
    Beginner = "Beginner"

class Student(Base):
    __tablename__ = 'students'

    user_id: Mapped[UUID] = mapped_column(Uuid , ForeignKey('users.id'), primary_key=True)
    learning_goal: Mapped[str] = mapped_column(String, nullable=False) # Сюда возможно можно добавить фиксированные значения типо Python , Java и тд
    knowledge_level: Mapped[Knowledge] = mapped_column(SQLAlchemyEnum(Knowledge))

