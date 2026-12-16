"""add reminders and notification logs

Revision ID: e5c8d1a7f3b4
Revises: d2b7e4c6a910
Create Date: 2026-12-14 20:50:18.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e5c8d1a7f3b4"
down_revision: Union[str, Sequence[str], None] = "d2b7e4c6a910"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

frequency_enum = sa.Enum("HOURLY", "DAILY", "WEEKLY", name="reminder_frequency")


def upgrade() -> None:
    op.create_table(
        "reminders",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("frequency", frequency_enum, nullable=False),
        sa.Column("send_time", sa.Time(timezone=False), nullable=False),
        sa.Column("timezone", sa.String(length=64), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_reminders_user_id"), "reminders", ["user_id"], unique=False)

    op.create_table(
        "reminder_courses",
        sa.Column("reminder_id", sa.Uuid(), nullable=False),
        sa.Column("course_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(["course_id"], ["courses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["reminder_id"], ["reminders.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("reminder_id", "course_id"),
    )

    op.create_table(
        "notification_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("reminder_id", sa.Uuid(), nullable=False),
        sa.Column("course_id", sa.Uuid(), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=False),
        sa.Column("message", sa.String(), nullable=False),
        sa.ForeignKeyConstraint(["course_id"], ["courses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["reminder_id"], ["reminders.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("reminder_id", "course_id", "scheduled_for", name="uq_notification_delivery"),
    )
    op.create_index(op.f("ix_notification_logs_reminder_id"), "notification_logs", ["reminder_id"], unique=False)
    op.create_index(op.f("ix_notification_logs_course_id"), "notification_logs", ["course_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_notification_logs_course_id"), table_name="notification_logs")
    op.drop_index(op.f("ix_notification_logs_reminder_id"), table_name="notification_logs")
    op.drop_table("notification_logs")
    op.drop_table("reminder_courses")
    op.drop_index(op.f("ix_reminders_user_id"), table_name="reminders")
    op.drop_table("reminders")
    frequency_enum.drop(op.get_bind(), checkfirst=True)
