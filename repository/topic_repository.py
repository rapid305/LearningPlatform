from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from models.topics_model import Topic, TopicPrerequisite


class TopicRepository:
    def __init__(self, session: AsyncSession):
        self.db = session

    async def list_for_course(self, course_id: UUID) -> list[Topic]:
        result = await self.db.execute(
            select(Topic)
            .where(Topic.course_id == course_id)
            .order_by(Topic.position.asc(), Topic.title.asc())
        )
        return list(result.scalars().all())

    async def get(self, topic_id: UUID) -> Topic | None:
        result = await self.db.get(Topic, topic_id)
        if isinstance(result, Topic):
            return result
        return None

    async def create(self, topic: Topic) -> Topic:
        self.db.add(topic)
        await self.db.flush()
        return topic

    async def update(self, topic: Topic, updates: dict) -> Topic:
        for field, value in updates.items():
            if value is not None:
                setattr(topic, field, value.strip() if field in {"title", "description", "content"} else value)
        await self.db.flush()
        return topic

    async def delete(self, topic: Topic) -> None:
        await self.db.delete(topic)
        await self.db.flush()

    async def get_prerequisites(self, topic_id: UUID) -> list[UUID]:
        result = await self.db.execute(
            select(TopicPrerequisite.prerequisite_id).where(TopicPrerequisite.topic_id == topic_id)
        )
        return list(result.scalars().all())

    async def replace_prerequisites(self, topic_id: UUID, prerequisite_ids: list[UUID]) -> None:
        await self.db.execute(delete(TopicPrerequisite).where(TopicPrerequisite.topic_id == topic_id))
        self.db.add_all([
            TopicPrerequisite(topic_id=topic_id, prerequisite_id=prerequisite_id)
            for prerequisite_id in prerequisite_ids
        ])
        await self.db.flush()

    async def get_course_graph(self, course_id: UUID) -> dict[UUID, list[UUID]]:
        topics = await self.list_for_course(course_id)
        graph = {topic.id: [] for topic in topics}
        topic_ids = set(graph)
        result = await self.db.execute(
            select(TopicPrerequisite.topic_id, TopicPrerequisite.prerequisite_id)
            .join(Topic, Topic.id == TopicPrerequisite.topic_id)
            .where(Topic.course_id == course_id)
        )
        for topic_id, prerequisite_id in result.all():
            if topic_id in topic_ids:
                graph[topic_id].append(prerequisite_id)
        return graph
