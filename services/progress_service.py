from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from db.connection import get_session
from models.courses_model import Course
from models.progress_model import CourseProgress
from models.topics_model import Topic
from models.users_model import User
from repository.course_repository import CourseEnrollmentRepository, CourseRepository
from repository.progress_repository import ProgressRepository
from repository.topic_repository import TopicRepository
from schemas.progress_schemas import (
    CourseProgressDetailsResponse,
    CourseProgressResponse,
    TopicKnowledgeUpdate,
    TopicProgressResponse,
    TopicProgressUpdate,
)
from services.auth_service import get_current_user

router = APIRouter(prefix="/progress", tags=["progress"])


async def require_course_enrollment(
    session: AsyncSession,
    user: User,
    course_id: UUID,
) -> Course:
    course = await CourseRepository(session).get(course_id)
    if course is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found")

    enrollment = await CourseEnrollmentRepository(session).get(user.id, course_id)
    if enrollment is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Course is not selected")
    return course


@router.get("/courses", response_model=list[CourseProgressResponse])
async def get_my_course_progress(
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[CourseProgress]:
    return await ProgressRepository(session).list_user_course_progress(current_user.id)


@router.get("/courses/{course_id}", response_model=CourseProgressDetailsResponse)
async def get_course_progress(
    course_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> CourseProgressDetailsResponse:
    await require_course_enrollment(session, current_user, course_id)
    repository = ProgressRepository(session)

    course_progress = await repository.get_course_progress(current_user.id, course_id)
    if course_progress is None:
        course_progress = await repository.initialize_course(current_user.id, course_id)
        await session.commit()

    topic_progress = await repository.list_course_topic_progress(current_user.id, course_id)
    topics = await TopicRepository(session).list_for_course(course_id)

    known_progress = {progress.topic_id: progress for progress in topic_progress}
    progress_items = []
    for topic in topics:
        progress = known_progress.get(topic.id)
        if progress is None:
            progress = await repository.initialize_topic_progress(current_user.id, course_id, topic.id)
        progress_items.append(progress)

    await session.commit()
    await repository.recalculate_course_progress(current_user.id, course_id)
    await session.commit()
    await session.refresh(course_progress)

    return CourseProgressDetailsResponse(
        course_id=course_progress.course_id,
        progress_percent=course_progress.progress_percent,
        started_at=course_progress.started_at,
        updated_at=course_progress.updated_at,
        completed_at=course_progress.completed_at,
        topics=[TopicProgressResponse.model_validate(item) for item in progress_items],
    )


@router.patch("/courses/{course_id}/topics/{topic_id}", response_model=TopicProgressResponse)
async def update_topic_progress(
    course_id: UUID,
    topic_id: UUID,
    data: TopicProgressUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
):
    await require_course_enrollment(session, current_user, course_id)

    topic = await TopicRepository(session).get(topic_id)
    if not isinstance(topic, Topic) or topic.course_id != course_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Topic not found")

    repository = ProgressRepository(session)
    progress = await repository.update_topic_status(
        user_id=current_user.id,
        topic_id=topic_id,
        course_id=course_id,
        status=data.status,
    )
    return TopicProgressResponse.model_validate(progress)


@router.patch("/courses/{course_id}/topics/{topic_id}/knowledge", response_model=TopicProgressResponse)
async def update_manual_topic_knowledge(
    course_id: UUID,
    topic_id: UUID,
    data: TopicKnowledgeUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
):
    await require_course_enrollment(session, current_user, course_id)

    topic = await TopicRepository(session).get(topic_id)
    if not isinstance(topic, Topic) or topic.course_id != course_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Topic not found")

    repository = ProgressRepository(session)
    progress = await repository.update_manual_status(
        user_id=current_user.id,
        topic_id=topic_id,
        course_id=course_id,
        manual_status=data.status,
    )
    return TopicProgressResponse.model_validate(progress)
