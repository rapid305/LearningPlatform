from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from models.progress_model import TopicKnowledgeStatus, TopicProgressStatus


class TopicProgressUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: TopicProgressStatus


class TopicKnowledgeUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: TopicKnowledgeStatus


class TopicProgressResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    topic_id: UUID
    course_id: UUID
    status: TopicProgressStatus
    started_at: datetime | None
    completed_at: datetime | None
    manual_status: TopicKnowledgeStatus | None
    manual_updated_at: datetime | None
    effective_status: TopicProgressStatus
    updated_at: datetime


class CourseProgressResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    course_id: UUID
    progress_percent: float = Field(ge=0, le=100)
    started_at: datetime
    updated_at: datetime
    completed_at: datetime | None


class CourseProgressDetailsResponse(CourseProgressResponse):
    topics: list[TopicProgressResponse]
