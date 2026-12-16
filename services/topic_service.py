from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from db.connection import get_session
from models.courses_model import Course
from models.progress_model import CourseProgress
from models.topics_model import Topic
from models.users_model import User
from repository.course_repository import CourseRepository
from repository.topic_repository import TopicRepository
from repository.progress_repository import ProgressRepository
from schemas.topic_schemas import (
    CourseStructureResponse,
    TopicCreate,
    TopicDependencyResponse,
    TopicPrerequisitesUpdate,
    TopicResponse,
    TopicUpdate,
)
from services.auth_service import get_current_user
from services.course_service import require_teacher

router = APIRouter(prefix="/courses/{course_id}/topics", tags=["topics"])


async def get_owned_course(
    course_id: UUID,
    current_user: User,
    session: AsyncSession,
) -> Course:
    await require_teacher(session, current_user)
    course = await CourseRepository(session).get(course_id)
    if course is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found")
    if course.teacher_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can manage only your own courses")
    return course


def has_cycle(graph: dict[UUID, list[UUID]]) -> bool:
    visiting: set[UUID] = set()
    visited: set[UUID] = set()

    def visit(topic_id: UUID) -> bool:
        if topic_id in visiting:
            return True
        if topic_id in visited:
            return False
        visiting.add(topic_id)
        for prerequisite_id in graph.get(topic_id, []):
            if prerequisite_id in graph and visit(prerequisite_id):
                return True
        visiting.remove(topic_id)
        visited.add(topic_id)
        return False

    return any(visit(topic_id) for topic_id in graph)


async def validate_prerequisites(
    repository: TopicRepository,
    course_id: UUID,
    topic_id: UUID,
    prerequisite_ids: list[UUID],
) -> None:
    if topic_id in prerequisite_ids:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="A topic cannot depend on itself")

    unique_ids = set(prerequisite_ids)
    if len(unique_ids) != len(prerequisite_ids):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Duplicate prerequisites are not allowed")

    for prerequisite_id in unique_ids:
        prerequisite = await repository.get(prerequisite_id)
        if prerequisite is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prerequisite topic not found")
        if prerequisite.course_id != course_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Prerequisites must belong to the same course")


@router.get("/structure", response_model=CourseStructureResponse)
async def get_course_structure(
    course_id: UUID,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> CourseStructureResponse:
    course = await CourseRepository(session).get(course_id)
    if course is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found")

    repository = TopicRepository(session)
    topics = await repository.list_for_course(course_id)
    graph = await repository.get_course_graph(course_id)
    topic_items = []
    for topic in topics:
        topic_items.append(TopicDependencyResponse(
            id=topic.id,
            title=topic.title,
            position=topic.position,
            prerequisite_ids=graph[topic.id],
        ))
    return CourseStructureResponse(course_id=course.id, title=course.title, topics=topic_items)


@router.get("", response_model=list[TopicResponse])
async def list_topics(
    course_id: UUID,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[Topic]:
    course = await CourseRepository(session).get(course_id)
    if course is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found")
    return await TopicRepository(session).list_for_course(course_id)


@router.get("/{topic_id}", response_model=TopicResponse)
async def get_topic(
    course_id: UUID,
    topic_id: UUID,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Topic:
    topic = await TopicRepository(session).get(topic_id)
    if topic is None or topic.course_id != course_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Topic not found")
    return topic


@router.post("", response_model=TopicResponse, status_code=status.HTTP_201_CREATED)
async def create_topic(
    course_id: UUID,
    data: TopicCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Topic:
    await get_owned_course(course_id, current_user, session)
    repository = TopicRepository(session)

    topic = Topic(
        course_id=course_id,
        title=data.title.strip(),
        description=data.description.strip(),
        content=data.content.strip(),
        position=data.position,
    )
    topic = await repository.create(topic)
    await validate_prerequisites(repository, course_id, topic.id, data.prerequisite_ids)
    await repository.replace_prerequisites(topic.id, data.prerequisite_ids)

    graph = await repository.get_course_graph(course_id)
    if has_cycle(graph):
        await session.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Circular topic dependency detected")

    await ProgressRepository(session).initialize_new_topic(topic.id, course_id)
    await session.commit()
    await session.refresh(topic)
    return topic


@router.patch("/{topic_id}", response_model=TopicResponse)
async def update_topic(
    course_id: UUID,
    topic_id: UUID,
    data: TopicUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Topic:
    await get_owned_course(course_id, current_user, session)
    repository = TopicRepository(session)
    topic = await repository.get(topic_id)
    if topic is None or topic.course_id != course_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Topic not found")

    await repository.update(topic, data.model_dump(exclude_unset=True))
    await session.commit()
    await session.refresh(topic)
    return topic


@router.put("/{topic_id}/prerequisites", response_model=TopicResponse)
async def update_topic_prerequisites(
    course_id: UUID,
    topic_id: UUID,
    data: TopicPrerequisitesUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Topic:
    await get_owned_course(course_id, current_user, session)
    repository = TopicRepository(session)
    topic = await repository.get(topic_id)
    if topic is None or topic.course_id != course_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Topic not found")

    await validate_prerequisites(repository, course_id, topic.id, data.prerequisite_ids)
    await repository.replace_prerequisites(topic.id, data.prerequisite_ids)
    graph = await repository.get_course_graph(course_id)
    if has_cycle(graph):
        await session.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Circular topic dependency detected")

    await session.commit()
    await session.refresh(topic)
    return topic


@router.delete("/{topic_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_topic(
    course_id: UUID,
    topic_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> None:
    await get_owned_course(course_id, current_user, session)
    repository = TopicRepository(session)
    topic = await repository.get(topic_id)
    if topic is None or topic.course_id != course_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Topic not found")
    await repository.delete(topic)

    progress_repository = ProgressRepository(session)
    course_progress_result = await session.execute(
        select(CourseProgress.user_id).where(CourseProgress.course_id == course_id)
    )
    user_ids = list(course_progress_result.scalars().all())
    await session.flush()
    for user_id in user_ids:
        await progress_repository.recalculate_course_progress(user_id, course_id)

    await session.commit()
