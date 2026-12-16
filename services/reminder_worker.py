import asyncio
import logging
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from db.connection import session_factory
from models.courses_model import Course
from models.reminders_model import NotificationLog, Reminder, ReminderCourse, ReminderFrequency

logger = logging.getLogger(__name__)


class NotificationProvider:
    def send(self, user_id, course_id, message: str) -> None:
        logger.info("Reminder notification: user=%s course=%s message=%s", user_id, course_id, message)


notification_provider = NotificationProvider()


def is_due(reminder: Reminder, now: datetime) -> bool:
    try:
        local_now = now.astimezone(ZoneInfo(reminder.timezone))
    except ZoneInfoNotFoundError:
        return False

    if reminder.frequency == ReminderFrequency.HOURLY:
        return local_now.minute == reminder.send_time.minute
    if reminder.frequency == ReminderFrequency.DAILY:
        return (
            local_now.hour == reminder.send_time.hour
            and local_now.minute == reminder.send_time.minute
        )

    if reminder.frequency == ReminderFrequency.WEEKLY:
        if not (
            local_now.hour == reminder.send_time.hour
            and local_now.minute == reminder.send_time.minute
        ):
            return False
    return True


async def process_reminders() -> None:
    now = datetime.now(UTC).replace(second=0, microsecond=0)

    async with session_factory() as session:
        result = await session.execute(select(Reminder).where(Reminder.is_active.is_(True)))
        reminders = list(result.scalars().all())

        for reminder in reminders:
            if not is_due(reminder, now):
                continue

            course_result = await session.execute(
                select(ReminderCourse.course_id).where(ReminderCourse.reminder_id == reminder.id)
            )
            course_ids = list(course_result.scalars().all())

            for course_id in course_ids:
                scheduled_for = now

                exists_result = await session.execute(
                    select(NotificationLog.id).where(
                        NotificationLog.reminder_id == reminder.id,
                        NotificationLog.course_id == course_id,
                        NotificationLog.scheduled_for == scheduled_for,
                    )
                )
                if exists_result.scalar_one_or_none() is not None:
                    continue

                if reminder.frequency == ReminderFrequency.WEEKLY:
                    latest_result = await session.execute(
                        select(NotificationLog.scheduled_for)
                        .where(
                            NotificationLog.reminder_id == reminder.id,
                            NotificationLog.course_id == course_id,
                        )
                        .order_by(NotificationLog.scheduled_for.desc())
                        .limit(1)
                    )
                    latest = latest_result.scalar_one_or_none()
                    if latest is not None and now - latest < timedelta(days=7):
                        continue

                course_result = await session.execute(select(Course.title).where(Course.id == course_id))
                course_title = course_result.scalar_one_or_none() or "your course"
                message = f"Time to continue learning: {course_title}"

                try:
                    log = NotificationLog(
                        reminder_id=reminder.id,
                        course_id=course_id,
                        sent_at=now,
                        scheduled_for=scheduled_for,
                        message=message,
                    )
                    session.add(log)
                    await session.commit()
                    notification_provider.send(reminder.user_id, course_id, message)
                except IntegrityError:
                    await session.rollback()


async def reminder_worker(stop_event: asyncio.Event) -> None:
    while not stop_event.is_set():
        await process_reminders()
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=60)
        except TimeoutError:
            continue
