from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.progress_model import (
    CourseProgress,
    TopicKnowledgeStatus,
    TopicProgress,
    TopicProgressStatus,
)
from models.topics_model import Topic


class ProgressRepository:
    def __init__(self, session: AsyncSession):
        self.db = session

    async def get_course_progress(self, user_id: UUID, course_id: UUID) -> CourseProgress | None:
        result = await self.db.execute(
            select(CourseProgress).where(
                CourseProgress.user_id == user_id,
                CourseProgress.course_id == course_id,
            )
        )
        return result.scalar_one_or_none()

    async def get_topic_progress(self, user_id: UUID, topic_id: UUID) -> TopicProgress | None:
        result = await self.db.execute(
            select(TopicProgress).where(
                TopicProgress.user_id == user_id,
                TopicProgress.topic_id == topic_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_course_topic_progress(self, user_id: UUID, course_id: UUID) -> list[TopicProgress]:
        result = await self.db.execute(
            select(TopicProgress)
            .where(
                TopicProgress.user_id == user_id,
                TopicProgress.course_id == course_id,
            )
            .order_by(TopicProgress.updated_at.desc())
        )
        return list(result.scalars().all())

    async def list_user_course_progress(self, user_id: UUID) -> list[CourseProgress]:
        result = await self.db.execute(
            select(CourseProgress)
            .where(CourseProgress.user_id == user_id)
            .order_by(CourseProgress.updated_at.desc())
        )
        return list(result.scalars().all())

    async def initialize_course(self, user_id: UUID, course_id: UUID) -> CourseProgress:
        course_progress = CourseProgress(
            user_id=user_id,
            course_id=course_id,
            progress_percent=0.0,
        )
        self.db.add(course_progress)

        topic_result = await self.db.execute(select(Topic).where(Topic.course_id == course_id))
        for topic in topic_result.scalars().all():
            self.db.add(TopicProgress(
                user_id=user_id,
                course_id=course_id,
                topic_id=topic.id,
                status=TopicProgressStatus.NOT_STARTED,
            ))

        await self.db.flush()
        return course_progress

    async def initialize_topic_progress(self, user_id: UUID, course_id: UUID, topic_id: UUID) -> TopicProgress:
        progress = TopicProgress(
            user_id=user_id,
            course_id=course_id,
            topic_id=topic_id,
            status=TopicProgressStatus.NOT_STARTED,
        )
        self.db.add(progress)
        await self.db.flush()
        return progress

    async def initialize_new_topic(self, topic_id: UUID, course_id: UUID) -> None:
        from models.progress_model import CourseProgress

        result = await self.db.execute(
            select(CourseProgress.user_id).where(CourseProgress.course_id == course_id)
        )
        user_ids = list(result.scalars().all())
        for user_id in user_ids:
            existing = await self.get_topic_progress(user_id, topic_id)
            if existing is None:
                self.db.add(TopicProgress(
                    user_id=user_id,
                    course_id=course_id,
                    topic_id=topic_id,
                    status=TopicProgressStatus.NOT_STARTED,
                ))
        await self.db.flush()
        for user_id in user_ids:
            await self.recalculate_course_progress(user_id, course_id)

    async def update_topic_status(
        self,
        user_id: UUID,
        topic_id: UUID,
        course_id: UUID,
        status: TopicProgressStatus,
    ) -> TopicProgress:
        progress = await self.get_topic_progress(user_id, topic_id)
        if progress is None:
            progress = TopicProgress(
                user_id=user_id,
                course_id=course_id,
                topic_id=topic_id,
                status=TopicProgressStatus.NOT_STARTED,
            )
            self.db.add(progress)

        now = datetime.now(UTC)
        progress.status = status
        progress.updated_at = now

        if status == TopicProgressStatus.NOT_STARTED:
            progress.started_at = None
            progress.completed_at = None
        elif status == TopicProgressStatus.IN_PROGRESS:
            if progress.started_at is None:
                progress.started_at = now
            progress.completed_at = None
        else:
            if progress.started_at is None:
                progress.started_at = now
            progress.completed_at = now

        await self.db.flush()
        await self.recalculate_course_progress(user_id, course_id)
        await self.db.commit()
        await self.db.refresh(progress)
        return progress

    async def update_manual_status(
        self,
        user_id: UUID,
        topic_id: UUID,
        course_id: UUID,
        manual_status: TopicKnowledgeStatus,
    ) -> TopicProgress:
        progress = await self.get_topic_progress(user_id, topic_id)
        if progress is None:
            progress = TopicProgress(
                user_id=user_id,
                course_id=course_id,
                topic_id=topic_id,
                status=TopicProgressStatus.NOT_STARTED,
            )
            self.db.add(progress)

        now = datetime.now(UTC)
        progress.manual_status = manual_status
        progress.manual_updated_at = now
        progress.updated_at = now

        if manual_status == TopicKnowledgeStatus.KNOW:
            progress.status = TopicProgressStatus.COMPLETED
            if progress.started_at is None:
                progress.started_at = now
            progress.completed_at = now
        else:
            progress.status = TopicProgressStatus.NOT_STARTED
            progress.started_at = None
            progress.completed_at = None

        await self.db.flush()
        await self.recalculate_course_progress(user_id, course_id)
        await self.db.commit()
        await self.db.refresh(progress)
        return progress

    async def recalculate_course_progress(self, user_id: UUID, course_id: UUID) -> CourseProgress:
        course_progress = await self.get_course_progress(user_id, course_id)
        if course_progress is None:
            course_progress = CourseProgress(
                user_id=user_id,
                course_id=course_id,
                progress_percent=0.0,
            )
            self.db.add(course_progress)

        topic_result = await self.db.execute(select(Topic).where(Topic.course_id == course_id))
        topics = list(topic_result.scalars().all())

        if not topics:
            course_progress.progress_percent = 0.0
            course_progress.completed_at = None
        else:
            topic_ids = [topic.id for topic in topics]
            progress_result = await self.db.execute(
                select(TopicProgress).where(
                    TopicProgress.user_id == user_id,
                    TopicProgress.topic_id.in_(topic_ids),
                )
            )
            progress_items = list(progress_result.scalars().all())
            progress_by_topic = {item.topic_id: item for item in progress_items}
            completed = sum(
                progress_by_topic[topic.id].effective_status == TopicProgressStatus.COMPLETED
                if topic.id in progress_by_topic
                else False
                for topic in topics
            )
            course_progress.progress_percent = round(completed / len(topics) * 100, 2)
            course_progress.completed_at = datetime.now(UTC) if completed == len(topics) else None

        course_progress.updated_at = datetime.now(UTC)
        await self.db.flush()
        return course_progress
