"""Supprime ip_device et filiale_ip : les IP viennent d'Elasticsearch.

Revision ID: 0004_drop_ip_device
Revises: 0003_referential
Create Date: 2026-11-30

Les équipements (IP, noms d'hôtes) ne sont plus stockés : ils sont lus à la
volée dans Elasticsearch, filtrés par les réseaux de la filiale. La base ne
garde que le référentiel filiale ↔ réseau.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0004_drop_ip_device"
down_revision: Union[str, None] = "0003_referential"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(sa.text("DROP TABLE IF EXISTS filiale_ip CASCADE"))
    op.execute(sa.text("DROP TABLE IF EXISTS ip_device CASCADE"))


def downgrade() -> None:
    op.create_table(
        "ip_device",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("ip_device", sa.String(length=45), nullable=False, unique=True),
        sa.Column("hostname", sa.String(length=255), nullable=True),
    )
    op.create_index("ix_ip_device_ip_device", "ip_device", ["ip_device"])

    op.create_table(
        "filiale_ip",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("id_filiale", sa.Integer(), nullable=False),
        sa.Column("id_ip_device", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["id_filiale"], ["filiales.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["id_ip_device"], ["ip_device.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("id_filiale", "id_ip_device", name="uq_filiale_ip"),
    )
    op.create_index("ix_filiale_ip_id_filiale", "filiale_ip", ["id_filiale"])
    op.create_index("ix_filiale_ip_id_ip_device", "filiale_ip", ["id_ip_device"])
