import logging
from typing import Annotated
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from db.connection import get_session
from models.reminders_model import NotificationLog, Reminder
from models.users_model import User
from repository.reminder_repository import NotificationLogRepository, ReminderRepository
from schemas.reminder_schemas import (
    NotificationLogResponse,
    ReminderCreate,
    ReminderResponse,
    ReminderUpdate,
)
from services.auth_service import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/reminders", tags=["reminders"])


def validate_timezone(timezone: str) -> None:
    try:
        ZoneInfo(timezone)
    except ZoneInfoNotFoundError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unknown timezone")


async def reminder_response(session: AsyncSession, reminder: Reminder) -> ReminderResponse:
    course_ids = await ReminderRepository(session).get_course_ids(reminder.id)
    return ReminderResponse(
        id=reminder.id,
        user_id=reminder.user_id,
        frequency=reminder.frequency,
        send_time=reminder.send_time,
        timezone=reminder.timezone,
        is_active=reminder.is_active,
        created_at=reminder.created_at,
        updated_at=reminder.updated_at,
        course_ids=course_ids,
    )


@router.post("", response_model=ReminderResponse, status_code=status.HTTP_201_CREATED)
async def create_reminder(
    data: ReminderCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ReminderResponse:
    validate_timezone(data.timezone)
    course_ids = list(dict.fromkeys(data.course_ids))

    repository = ReminderRepository(session)
    try:
        await repository.validate_enrolled_courses(current_user.id, course_ids)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    reminder = Reminder(
        user_id=current_user.id,
        frequency=data.frequency,
        send_time=data.send_time,
        timezone=data.timezone,
        is_active=data.is_active,
    )
    reminder = await repository.create(reminder, course_ids)
    return await reminder_response(session, reminder)


@router.get("", response_model=list[ReminderResponse])
async def list_reminders(
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[ReminderResponse]:
    repository = ReminderRepository(session)
    reminders = await repository.list_for_user(current_user.id)
    return [await reminder_response(session, reminder) for reminder in reminders]


@router.get("/logs", response_model=list[NotificationLogResponse])
async def list_notification_logs(
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[NotificationLog]:
    return await NotificationLogRepository(session).list_for_user(current_user.id)


@router.get("/{reminder_id}", response_model=ReminderResponse)
async def get_reminder(
    reminder_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ReminderResponse:
    reminder = await ReminderRepository(session).get(reminder_id)
    if reminder is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reminder not found")
    if reminder.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can manage only your own reminders")
    return await reminder_response(session, reminder)


@router.patch("/{reminder_id}", response_model=ReminderResponse)
async def update_reminder(
    reminder_id: UUID,
    data: ReminderUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ReminderResponse:
    repository = ReminderRepository(session)
    reminder = await repository.get(reminder_id)
    if reminder is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reminder not found")
    if reminder.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can manage only your own reminders")

    updates = data.model_dump(exclude_unset=True, exclude={"course_ids"})
    course_ids = data.course_ids
    if course_ids is not None:
        course_ids = list(dict.fromkeys(course_ids))
        try:
            await repository.validate_enrolled_courses(current_user.id, course_ids)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    timezone = updates.get("timezone")
    if isinstance(timezone, str):
        validate_timezone(timezone)

    reminder = await repository.update(reminder, updates, course_ids)
    return await reminder_response(session, reminder)


@router.post("/{reminder_id}/disable", response_model=ReminderResponse)
async def disable_reminder(
    reminder_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ReminderResponse:
    repository = ReminderRepository(session)
    reminder = await repository.get(reminder_id)
    if reminder is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reminder not found")
    if reminder.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can manage only your own reminders")
    reminder = await repository.update(reminder, {"is_active": False}, None)
    return await reminder_response(session, reminder)


@router.delete("/{reminder_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_reminder(
    reminder_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> None:
    repository = ReminderRepository(session)
    reminder = await repository.get(reminder_id)
    if reminder is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reminder not found")
    if reminder.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can manage only your own reminders")
    await repository.delete(reminder)
