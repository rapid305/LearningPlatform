from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from db.connection import get_session
from models.course_enrollments_model import CourseEnrollment
from models.courses_model import Course
from models.roles_model import Role, UserRoles
from models.teachers_model import Teacher
from models.users_model import User
from repository.course_repository import CourseEnrollmentRepository, CourseRepository
from repository.progress_repository import ProgressRepository
from schemas.course_schemas import (
    CourseCreate,
    CourseEnrollmentResponse,
    CourseResponse,
    CourseUpdate,
)
from services.auth_service import get_current_user

router = APIRouter(prefix="/courses", tags=["courses"])


async def require_teacher(session: AsyncSession, user: User) -> Teacher:
    role_result = await session.execute(select(Role).where(Role.id == user.role_id))
    role = role_result.scalar_one_or_none()
    if role is None or role.roles != UserRoles.TEACHER:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Teacher role required")

    teacher_result = await session.execute(select(Teacher).where(Teacher.user_id == user.id))
    teacher = teacher_result.scalar_one_or_none()
    if teacher is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Teacher profile required")
    return teacher


@router.get("", response_model=list[CourseResponse])
async def list_courses(
    session: Annotated[AsyncSession, Depends(get_session)],
    active_only: bool = True,
) -> list[Course]:
    return await CourseRepository(session).list(active_only=active_only)


@router.get("/me/enrollments", response_model=list[CourseEnrollmentResponse])
async def list_my_enrollments(
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[CourseEnrollment]:
    return await CourseEnrollmentRepository(session).list_for_user(current_user.id)


@router.get("/{course_id}", response_model=CourseResponse)
async def get_course(
    course_id: UUID,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Course:
    course = await CourseRepository(session).get(course_id)
    if course is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found")
    return course


@router.post("", response_model=CourseResponse, status_code=status.HTTP_201_CREATED)
async def create_course(
    data: CourseCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Course:
    teacher = await require_teacher(session, current_user)
    repository = CourseRepository(session)
    course = Course(
        title=data.title.strip(),
        description=data.description.strip(),
        teacher_id=teacher.user_id,
        is_active=data.is_active,
    )
    return await repository.create(course)


@router.patch("/{course_id}", response_model=CourseResponse)
async def update_course(
    course_id: UUID,
    data: CourseUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Course:
    teacher = await require_teacher(session, current_user)
    repository = CourseRepository(session)
    course = await repository.get(course_id)
    if course is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found")
    if course.teacher_id != teacher.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can edit only your own courses")

    updates = data.model_dump(exclude_unset=True)
    if "title" in updates:
        updates["title"] = updates["title"].strip()
    if "description" in updates:
        updates["description"] = updates["description"].strip()
    return await repository.update(course, updates)


@router.delete("/{course_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_course(
    course_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> None:
    teacher = await require_teacher(session, current_user)
    repository = CourseRepository(session)
    course = await repository.get(course_id)
    if course is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found")
    if course.teacher_id != teacher.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can delete only your own courses")
    await repository.delete(course)


@router.post("/{course_id}/enroll", response_model=CourseEnrollmentResponse, status_code=status.HTTP_201_CREATED)
@router.post("/{course_id}/select", response_model=CourseEnrollmentResponse, status_code=status.HTTP_201_CREATED)
async def enroll_in_course(
    course_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> CourseEnrollment:
    course = await CourseRepository(session).get(course_id)
    if course is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found")
    if not course.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Course is not active")

    repository = CourseEnrollmentRepository(session)
    existing = await repository.get(current_user.id, course_id)
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Course already selected")

    enrollment = CourseEnrollment(user_id=current_user.id, course_id=course_id)
    enrollment = await repository.create(enrollment)
    await ProgressRepository(session).initialize_course(current_user.id, course_id)
    await session.commit()
    return enrollment


@router.delete("/{course_id}/enroll", status_code=status.HTTP_204_NO_CONTENT)
@router.delete("/{course_id}/cancel", status_code=status.HTTP_204_NO_CONTENT)
async def unenroll_from_course(
    course_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> None:
    repository = CourseEnrollmentRepository(session)
    enrollment = await repository.get(current_user.id, course_id)
    if enrollment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course enrollment not found")
    await repository.delete(enrollment)
