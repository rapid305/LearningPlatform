from datetime import UTC, datetime, time

import pytest
from sqlalchemy import select

from models.reminders_model import NotificationLog, ReminderFrequency


async def register(client, email, role="student"):
    response = await client.post("/register", json={
        "email": email,
        "password": "password123",
        "first_name": "Test",
        "last_name": "User",
        "age": 20,
        "role": role,
    })
    assert response.status_code == 201, response.text
    return response.json()


async def login(client, email):
    response = await client.post("/login", json={
        "email": email,
        "password": "password123",
    })
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.mark.asyncio
async def test_auth_registration_duplicate_and_login(client):
    student = await register(client, "student@example.com")
    assert student["email"] == "student@example.com"

    duplicate = await client.post("/register", json={
        "email": "student@example.com",
        "password": "password123",
        "first_name": "Test",
        "last_name": "User",
        "age": 20,
        "role": "student",
    })
    assert duplicate.status_code == 409

    headers = await login(client, "student@example.com")
    me = await client.get("/users/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == "student@example.com"


@pytest.mark.asyncio
async def test_course_topic_enrollment_and_progress_scenarios(client):
    teacher = await register(client, "teacher@example.com", role="teacher")
    student = await register(client, "learner@example.com", role="student")
    teacher_headers = await login(client, "teacher@example.com")
    student_headers = await login(client, "learner@example.com")

    other_teacher = await register(client, "other-teacher@example.com", role="teacher")
    other_teacher_headers = await login(client, "other-teacher@example.com")

    forbidden = await client.post("/courses", headers=student_headers, json={
        "title": "Forbidden",
        "description": "Student cannot create",
    })
    assert forbidden.status_code == 403

    created = await client.post("/courses", headers=teacher_headers, json={
        "title": "Python Basics",
        "description": "Learn Python",
        "is_active": True,
    })
    assert created.status_code == 201, created.text
    course = created.json()
    assert course["teacher_id"] == teacher["id"]

    other_edit = await client.patch(f"/courses/{course['id']}", headers=other_teacher_headers, json={
        "title": "Stolen title",
    })
    assert other_edit.status_code == 403

    missing = await client.get("/courses/00000000-0000-0000-0000-000000000000")
    assert missing.status_code == 404

    updated = await client.patch(f"/courses/{course['id']}", headers=teacher_headers, json={
        "title": "Python Fundamentals",
        "is_active": False,
    })
    assert updated.status_code == 200
    assert updated.json()["title"] == "Python Fundamentals"
    assert updated.json()["is_active"] is False

    inactive_list = await client.get("/courses", headers=student_headers)
    assert course["id"] not in [item["id"] for item in inactive_list.json()]

    activated = await client.patch(f"/courses/{course['id']}", headers=teacher_headers, json={
        "is_active": True,
    })
    assert activated.status_code == 200

    student_topic = await client.post(f"/courses/{course['id']}/topics", headers=student_headers, json={
        "title": "Forbidden Topic",
        "description": "Student cannot create",
        "content": "Forbidden",
        "position": 1,
        "prerequisite_ids": [],
    })
    assert student_topic.status_code == 403

    first_topic = await client.post(f"/courses/{course['id']}/topics", headers=teacher_headers, json={
        "title": "Variables",
        "description": "Variables overview",
        "content": "Learn variables",
        "position": 1,
        "prerequisite_ids": [],
    })
    assert first_topic.status_code == 201, first_topic.text

    second_topic = await client.post(f"/courses/{course['id']}/topics", headers=teacher_headers, json={
        "title": "Functions",
        "description": "Functions overview",
        "content": "Learn functions",
        "position": 2,
        "prerequisite_ids": [first_topic.json()["id"]],
    })
    assert second_topic.status_code == 201, second_topic.text

    cycle = await client.put(
        f"/courses/{course['id']}/topics/{first_topic.json()['id']}/prerequisites",
        headers=teacher_headers,
        json={"prerequisite_ids": [second_topic.json()["id"]]},
    )
    assert cycle.status_code == 400

    structure = await client.get(f"/courses/{course['id']}/topics/structure")
    assert structure.status_code == 200
    assert len(structure.json()["topics"]) == 2

    enrollment = await client.post(f"/courses/{course['id']}/select", headers=student_headers)
    assert enrollment.status_code == 201, enrollment.text

    duplicate_enrollment = await client.post(f"/courses/{course['id']}/enroll", headers=student_headers)
    assert duplicate_enrollment.status_code == 409

    progress = await client.get(f"/progress/courses/{course['id']}", headers=student_headers)
    assert progress.status_code == 200
    assert progress.json()["progress_percent"] == 0

    completed = await client.patch(
        f"/progress/courses/{course['id']}/topics/{first_topic.json()['id']}",
        headers=student_headers,
        json={"status": "COMPLETED"},
    )
    assert completed.status_code == 200

    after_auto = await client.get(f"/progress/courses/{course['id']}", headers=student_headers)
    assert after_auto.json()["progress_percent"] == 50.0

    manual = await client.patch(
        f"/progress/courses/{course['id']}/topics/{second_topic.json()['id']}/knowledge",
        headers=student_headers,
        json={"status": "KNOW"},
    )
    assert manual.status_code == 200

    after_manual = await client.get(f"/progress/courses/{course['id']}", headers=student_headers)
    assert after_manual.json()["progress_percent"] == 100.0

    dont_know = await client.patch(
        f"/progress/courses/{course['id']}/topics/{second_topic.json()['id']}/knowledge",
        headers=student_headers,
        json={"status": "DON'T KNOW"},
    )
    assert dont_know.status_code == 200

    after_reset = await client.get(f"/progress/courses/{course['id']}", headers=student_headers)
    assert after_reset.json()["progress_percent"] == 50.0


@pytest.mark.asyncio
async def test_reminder_creation_logs_and_duplicate_delivery(client, session_factory, monkeypatch):
    student = await register(client, "reminder@example.com", role="student")
    headers = await login(client, "reminder@example.com")

    teacher = await register(client, "course-owner@example.com", role="teacher")
    teacher_headers = await login(client, "course-owner@example.com")
    course_response = await client.post("/courses", headers=teacher_headers, json={
        "title": "Reminder Course",
        "description": "Course for reminder tests",
    })
    assert course_response.status_code == 201
    course_id = course_response.json()["id"]

    enrolled = await client.post(f"/courses/{course_id}/enroll", headers=headers)
    assert enrolled.status_code == 201

    now = datetime.now(UTC)
    reminder_response = await client.post("/reminders", headers=headers, json={
        "frequency": "HOURLY",
        "send_time": f"{now.strftime('%H:%M')}",
        "timezone": "UTC",
        "course_ids": [course_id],
        "is_active": True,
    })
    assert reminder_response.status_code == 201, reminder_response.text

    reminder = reminder_response.json()
    disabled = await client.post(f"/reminders/{reminder['id']}/disable", headers=headers)
    assert disabled.status_code == 200
    assert disabled.json()["is_active"] is False

    enabled = await client.patch(f"/reminders/{reminder['id']}", headers=headers, json={
        "is_active": True,
    })
    assert enabled.status_code == 200

    from services import reminder_worker
    monkeypatch.setattr(reminder_worker, "session_factory", session_factory)

    await reminder_worker.process_reminders()
    await reminder_worker.process_reminders()

    async with session_factory() as session:
        result = await session.execute(select(NotificationLog))
        logs = list(result.scalars().all())
        assert len(logs) == 1
