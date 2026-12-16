import uuid
from datetime import UTC, datetime
from enum import Enum

from sqlalchemy import DateTime, Enum as SQLAlchemyEnum, Float, ForeignKey, ForeignKeyConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from db.connection import Base


class TopicProgressStatus(str, Enum):
    NOT_STARTED = "NOT_STARTED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"


class TopicKnowledgeStatus(str, Enum):
    KNOW = "KNOW"
    DONT_KNOW = "DON'T KNOW"


class CourseProgress(Base):
    __tablename__ = "course_progress"

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    course_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    progress_percent: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC), onupdate=lambda: datetime.now(UTC))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        ForeignKeyConstraint(
            ["user_id", "course_id"],
            ["course_enrollments.user_id", "course_enrollments.course_id"],
            ondelete="CASCADE",
        ),
    )


class TopicProgress(Base):
    __tablename__ = "topic_progress"

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    topic_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("topics.id", ondelete="CASCADE"), primary_key=True)
    course_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    status: Mapped[TopicProgressStatus] = mapped_column(
        SQLAlchemyEnum(TopicProgressStatus, name="topic_progress_status", create_constraint=True),
        nullable=False,
        default=TopicProgressStatus.NOT_STARTED,
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    manual_status: Mapped[TopicKnowledgeStatus | None] = mapped_column(
        SQLAlchemyEnum(TopicKnowledgeStatus, name="topic_knowledge_status", create_constraint=True),
        nullable=True,
    )
    manual_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC), onupdate=lambda: datetime.now(UTC))

    @property
    def effective_status(self) -> TopicProgressStatus:
        if self.manual_status == TopicKnowledgeStatus.KNOW:
            return TopicProgressStatus.COMPLETED
        if self.manual_status == TopicKnowledgeStatus.DONT_KNOW:
            return TopicProgressStatus.NOT_STARTED
        return self.status

    __table_args__ = (
        ForeignKeyConstraint(
            ["user_id", "course_id"],
            ["course_progress.user_id", "course_progress.course_id"],
            ondelete="CASCADE",
        ),
    )
