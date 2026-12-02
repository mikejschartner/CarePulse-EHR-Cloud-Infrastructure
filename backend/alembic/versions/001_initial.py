"""initial schema

Revision ID: 001
Revises:
Create Date: 2026-12-02
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Bootstrap uses Base.metadata.create_all; this revision documents the schema for Alembic history.
    op.execute("SELECT 1")


def downgrade() -> None:
    pass
