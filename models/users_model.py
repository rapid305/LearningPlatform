import uuid

from db.connection import Base
from uuid import UUID
from sqlalchemy.orm import mapped_column, Mapped
from sqlalchemy import Uuid, String, ForeignKey, Integer


class User(Base):
    __tablename__ = 'users'

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    role_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey('roles.id'), nullable=False)
    email: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    first_name: Mapped[str] = mapped_column(String, nullable=False)
    last_name: Mapped[str] = mapped_column(String, nullable=False)
    age: Mapped[int] = mapped_column(Integer, nullable= False)
