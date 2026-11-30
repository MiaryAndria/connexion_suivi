"""Table app_settings pour le backoffice.

Revision ID: 0002_app_settings
Revises: 0001_initial
Create Date: 2026-11-24
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from app.db.base import Base
import app.models  # noqa: F401

revision: str = "0002_app_settings"
down_revision: Union[str, None] = "0001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    Base.metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    op.execute(sa.text("DROP TABLE IF EXISTS app_settings"))
