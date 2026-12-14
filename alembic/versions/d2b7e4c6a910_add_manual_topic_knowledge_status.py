"""add manual topic knowledge status

Revision ID: d2b7e4c6a910
Revises: c1a3e7d8f4b2
Create Date: 2026-12-14 20:34:51.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d2b7e4c6a910"
down_revision: Union[str, Sequence[str], None] = "c1a3e7d8f4b2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

knowledge_status = sa.Enum("KNOW", "DON'T KNOW", name="topic_knowledge_status")


def upgrade() -> None:
    knowledge_status.create(op.get_bind(), checkfirst=True)
    op.add_column("topic_progress", sa.Column("manual_status", knowledge_status, nullable=True))
    op.add_column("topic_progress", sa.Column("manual_updated_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("topic_progress", "manual_updated_at")
    op.drop_column("topic_progress", "manual_status")
    knowledge_status.drop(op.get_bind(), checkfirst=True)
