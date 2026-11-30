"""Supprime ports et operateurs : le mapping port → opérateur reste au backoffice.

Revision ID: 0005_drop_ports
Revises: 0004_drop_ip_device
Create Date: 2026-11-30

Le libellé des sorties (port3 → Orange) est déjà géré par
`app_settings.label_mapping`, modifiable depuis le backoffice et utilisé
directement dans les agrégations Elasticsearch. Les tables ports/operateurs
faisaient doublon.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0005_drop_ports"
down_revision: Union[str, None] = "0004_drop_ip_device"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(sa.text("DROP TABLE IF EXISTS operateurs CASCADE"))
    op.execute(sa.text("DROP TABLE IF EXISTS ports CASCADE"))


def downgrade() -> None:
    op.create_table(
        "ports",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("valeur", sa.String(length=64), nullable=False, unique=True),
    )
    op.create_index("ix_ports_valeur", "ports", ["valeur"])

    op.create_table(
        "operateurs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("id_port", sa.Integer(), nullable=False, unique=True),
        sa.Column("nom_operateur", sa.String(length=255), nullable=False),
        sa.ForeignKeyConstraint(["id_port"], ["ports.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_operateurs_id_port", "operateurs", ["id_port"])
