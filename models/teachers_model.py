from db.connection import Base
from uuid import UUID
from sqlalchemy.orm import mapped_column, Mapped
from sqlalchemy import Uuid, String, ForeignKey


class Teacher(Base):
    __tablename__ = 'teachers'

    user_id: Mapped[UUID] = mapped_column(Uuid , ForeignKey('users.id'), primary_key=True)
    specialization: Mapped[str] = mapped_column(String , nullable=True) # Можно добавить фиксированные значения по специализации ( Преподаватель по программированию) и тд
    experience: Mapped[str] = mapped_column(String , nullable=True) # Здесь можно добавить на фронте скролл панельку что бы показать опыт работы в годах и месяцах
    bio: Mapped[str] = mapped_column(String , nullable=True)

