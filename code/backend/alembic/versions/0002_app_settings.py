"""Table app_settings pour le backoffice.

Revision ID: 0002_app_settings
Revises: 0001_initial
Create Date: 2026-11-24

Note : cette migration utilisait `Base.metadata.create_all()`, qui créait aussi
les tables du référentiel. Elle crée désormais uniquement `app_settings`,
d'après app/models/setting.py.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002_app_settings"
down_revision: Union[str, None] = "0001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "app_settings",
        sa.Column("key", sa.String(length=60), primary_key=True),
        sa.Column("value", sa.String(length=500), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )


def downgrade() -> None:
    op.execute(sa.text("DROP TABLE IF EXISTS app_settings"))
