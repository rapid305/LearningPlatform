from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class TopicCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=255)
    description: str = Field(min_length=1)
    content: str = Field(min_length=1)
    position: int = Field(ge=1)
    prerequisite_ids: list[UUID] = Field(default_factory=list)


class TopicUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, min_length=1)
    content: str | None = Field(default=None, min_length=1)
    position: int | None = Field(default=None, ge=1)


class TopicPrerequisitesUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prerequisite_ids: list[UUID] = Field(default_factory=list)


class TopicResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    course_id: UUID
    title: str
    description: str
    content: str
    position: int


class TopicDependencyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    position: int
    prerequisite_ids: list[UUID]


class CourseStructureResponse(BaseModel):
    course_id: UUID
    title: str
    topics: list[TopicDependencyResponse]
