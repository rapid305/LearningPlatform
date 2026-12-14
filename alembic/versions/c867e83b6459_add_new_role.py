"""Add new role

Revision ID: c867e83b6459
Revises: db61d88658ea
Create Date: 2026-12-09 13:43:58.846438

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c867e83b6459'
down_revision: Union[str, Sequence[str], None] = 'db61d88658ea'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # В PostgreSQL добавление значения в ENUM должно выполняться вне блока транзакции
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE user_role ADD VALUE IF NOT EXISTS 'admin'")


def downgrade() -> None:
    # PostgreSQL не поддерживает простое удаление значения из ENUM (DROP VALUE).
    # Откат требует пересоздания типа, если это действительно необходимо.
    pass
