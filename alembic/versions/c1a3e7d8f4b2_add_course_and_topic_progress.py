"""add course and topic progress

Revision ID: c1a3e7d8f4b2
Revises: f4a8c2d91e30
Create Date: 2026-12-14 20:24:39.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c1a3e7d8f4b2"
down_revision: Union[str, Sequence[str], None] = "f4a8c2d91e30"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

progress_status = sa.Enum(
    "NOT_STARTED",
    "IN_PROGRESS",
    "COMPLETED",
    name="topic_progress_status",
)


def upgrade() -> None:
    op.create_table(
        "course_progress",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("course_id", sa.Uuid(), nullable=False),
        sa.Column("progress_percent", sa.Float(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["user_id", "course_id"],
            ["course_enrollments.user_id", "course_enrollments.course_id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id", "course_id"),
    )

    op.create_table(
        "topic_progress",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("topic_id", sa.Uuid(), nullable=False),
        sa.Column("course_id", sa.Uuid(), nullable=False),
        sa.Column("status", progress_status, nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["topic_id"], ["topics.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["user_id", "course_id"],
            ["course_progress.user_id", "course_progress.course_id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id", "topic_id"),
    )


def downgrade() -> None:
    op.drop_table("topic_progress")
    op.drop_table("course_progress")
    progress_status.drop(op.get_bind(), checkfirst=True)
