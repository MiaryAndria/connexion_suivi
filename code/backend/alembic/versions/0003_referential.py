"""Référentiel réseau : filiales, réseaux, IP et opérateurs.

Revision ID: 0003_referential
Revises: 0002_app_settings
Create Date: 2026-11-30
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0003_referential"
down_revision: Union[str, None] = "0002_app_settings"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "filiales",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("nom", sa.String(length=500), nullable=False, unique=True),
    )
    op.create_index("ix_filiales_nom", "filiales", ["nom"])

    op.create_table(
        "reseaux",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("valeur", sa.String(length=45), nullable=False, unique=True),
    )
    op.create_index("ix_reseaux_valeur", "reseaux", ["valeur"])

    op.create_table(
        "reseau_filiale",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("id_reseau", sa.Integer(), nullable=False),
        sa.Column("id_filiale", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["id_reseau"], ["reseaux.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["id_filiale"], ["filiales.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("id_reseau", "id_filiale", name="uq_reseau_filiale"),
    )
    op.create_index("ix_reseau_filiale_id_reseau", "reseau_filiale", ["id_reseau"])
    op.create_index("ix_reseau_filiale_id_filiale", "reseau_filiale", ["id_filiale"])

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


def downgrade() -> None:
    for table in (
        "operateurs",
        "ports",
        "filiale_ip",
        "ip_device",
        "reseau_filiale",
        "reseaux",
        "filiales",
    ):
        op.execute(sa.text(f"DROP TABLE IF EXISTS {table} CASCADE"))
