from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from models.course_enrollments_model import CourseEnrollment
from models.reminders_model import NotificationLog, Reminder, ReminderCourse


class ReminderRepository:
    def __init__(self, session: AsyncSession):
        self.db = session

    async def list_for_user(self, user_id: UUID) -> list[Reminder]:
        result = await self.db.execute(
            select(Reminder).where(Reminder.user_id == user_id).order_by(Reminder.created_at.desc())
        )
        return list(result.scalars().all())

    async def get(self, reminder_id: UUID) -> Reminder | None:
        result = await self.db.get(Reminder, reminder_id)
        if isinstance(result, Reminder):
            return result
        return None

    async def get_course_ids(self, reminder_id: UUID) -> list[UUID]:
        result = await self.db.execute(
            select(ReminderCourse.course_id).where(ReminderCourse.reminder_id == reminder_id)
        )
        return list(result.scalars().all())

    async def validate_enrolled_courses(self, user_id: UUID, course_ids: list[UUID]) -> None:
        unique_ids = list(dict.fromkeys(course_ids))
        if not unique_ids:
            return
        result = await self.db.execute(
            select(CourseEnrollment.course_id).where(
                CourseEnrollment.user_id == user_id,
                CourseEnrollment.course_id.in_(unique_ids),
            )
        )
        enrolled_ids = set(result.scalars().all())
        if enrolled_ids != set(unique_ids):
            raise ValueError("All reminder courses must be selected by the user")

    async def create(self, reminder: Reminder, course_ids: list[UUID]) -> Reminder:
        self.db.add(reminder)
        await self.db.flush()
        self.db.add_all([
            ReminderCourse(reminder_id=reminder.id, course_id=course_id)
            for course_id in course_ids
        ])
        await self.db.commit()
        await self.db.refresh(reminder)
        return reminder

    async def update(self, reminder: Reminder, updates: dict, course_ids: list[UUID] | None) -> Reminder:
        for field, value in updates.items():
            setattr(reminder, field, value)

        if course_ids is not None:
            await self.db.execute(delete(ReminderCourse).where(ReminderCourse.reminder_id == reminder.id))
            await self.db.flush()
            self.db.add_all([
                ReminderCourse(reminder_id=reminder.id, course_id=course_id)
                for course_id in course_ids
            ])

        await self.db.commit()
        await self.db.refresh(reminder)
        return reminder

    async def delete(self, reminder: Reminder) -> None:
        await self.db.delete(reminder)
        await self.db.commit()


class NotificationLogRepository:
    def __init__(self, session: AsyncSession):
        self.db = session

    async def list_for_user(self, user_id: UUID) -> list[NotificationLog]:
        result = await self.db.execute(
            select(NotificationLog)
            .join(Reminder, Reminder.id == NotificationLog.reminder_id)
            .where(Reminder.user_id == user_id)
            .order_by(NotificationLog.sent_at.desc())
        )
        return list(result.scalars().all())

    async def exists(self, reminder_id: UUID, course_id: UUID, scheduled_for) -> bool:
        result = await self.db.execute(
            select(NotificationLog.id).where(
                NotificationLog.reminder_id == reminder_id,
                NotificationLog.course_id == course_id,
                NotificationLog.scheduled_for == scheduled_for,
            )
        )
        return result.scalar_one_or_none() is not None

    async def create(self, log: NotificationLog) -> NotificationLog:
        self.db.add(log)
        await self.db.commit()
        await self.db.refresh(log)
        return log
