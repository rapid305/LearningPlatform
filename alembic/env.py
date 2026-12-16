from logging.config import fileConfig

from asyncpg import Connection

from db.connection import Base, engine
import asyncio

from alembic import context

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

from models.roles_model import Role
from models.users_model import User
from models.teachers_model import Teacher
from models.students_model import Student
from models.courses_model import Course
from models.course_enrollments_model import CourseEnrollment
from models.topics_model import Topic, TopicPrerequisite
from models.progress_model import CourseProgress, TopicProgress
from models.reminders_model import Reminder, ReminderCourse, NotificationLog
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.

    """
    url = engine.url.render_as_string(hide_password=False)
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
  context.configure(connection=connection, target_metadata=target_metadata)

  with context.begin_transaction():
    context.run_migrations()


async def run_async_migrations() -> None:
  # Use our engine directly without need for initial URL for alembic
  async with engine.connect() as connection:
    await connection.run_sync(do_run_migrations)

  await engine.dispose()


def run_migrations_online() -> None:
  asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
