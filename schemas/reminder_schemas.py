from datetime import datetime, time
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from models.reminders_model import ReminderFrequency


class ReminderCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    frequency: ReminderFrequency
    send_time: time
    timezone: str = Field(default="UTC", min_length=1, max_length=64)
    course_ids: list[UUID] = Field(min_length=1)
    is_active: bool = True


class ReminderUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    frequency: ReminderFrequency | None = None
    send_time: time | None = None
    timezone: str | None = Field(default=None, min_length=1, max_length=64)
    course_ids: list[UUID] | None = Field(default=None, min_length=1)
    is_active: bool | None = None


class ReminderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    frequency: ReminderFrequency
    send_time: time
    timezone: str
    is_active: bool
    created_at: datetime
    updated_at: datetime
    course_ids: list[UUID] = Field(default_factory=list)


class NotificationLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    reminder_id: UUID
    course_id: UUID
    sent_at: datetime
    scheduled_for: datetime
    message: str
