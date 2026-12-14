from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.course_enrollments_model import CourseEnrollment
from models.courses_model import Course


class CourseRepository:
    def __init__(self, session: AsyncSession):
        self.db = session

    async def list(self, active_only: bool = True) -> list[Course]:
        query = select(Course)
        if active_only:
            query = query.where(Course.is_active.is_(True))
        query = query.order_by(Course.created_at.desc())
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def get(self, course_id: UUID) -> Course | None:
        result = await self.db.get(Course, course_id)
        if isinstance(result, Course):
            return result
        return None

    async def create(self, course: Course) -> Course:
        self.db.add(course)
        await self.db.commit()
        await self.db.refresh(course)
        return course

    async def update(self, course: Course, updates: dict) -> Course:
        for field, value in updates.items():
            if value is not None:
                setattr(course, field, value)
        await self.db.commit()
        await self.db.refresh(course)
        return course

    async def delete(self, course: Course) -> None:
        await self.db.delete(course)
        await self.db.commit()


class CourseEnrollmentRepository:
    def __init__(self, session: AsyncSession):
        self.db = session

    async def get(self, user_id: UUID, course_id: UUID) -> CourseEnrollment | None:
        result = await self.db.execute(
            select(CourseEnrollment).where(
                CourseEnrollment.user_id == user_id,
                CourseEnrollment.course_id == course_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_for_user(self, user_id: UUID) -> list[CourseEnrollment]:
        result = await self.db.execute(
            select(CourseEnrollment)
            .where(CourseEnrollment.user_id == user_id)
            .order_by(CourseEnrollment.selected_at.desc())
        )
        return list(result.scalars().all())

    async def create(self, enrollment: CourseEnrollment) -> CourseEnrollment:
        self.db.add(enrollment)
        await self.db.commit()
        await self.db.refresh(enrollment)
        return enrollment

    async def delete(self, enrollment: CourseEnrollment) -> None:
        await self.db.delete(enrollment)
        await self.db.commit()
