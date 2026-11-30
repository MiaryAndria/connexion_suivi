"""Référentiel : filiales, réseaux, ports et opérateurs.

Les IP des équipements ne sont pas stockées : elles sont lues à la volée dans
Elasticsearch, filtrées par les réseaux de la filiale.
"""

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Filiale(Base):
    """Filiale (site) du référentiel réseau."""

    __tablename__ = "filiales"

    id: Mapped[int] = mapped_column(primary_key=True)
    nom: Mapped[str] = mapped_column(String(500), unique=True, index=True)

    reseaux: Mapped[list["ReseauFiliale"]] = relationship(
        back_populates="filiale", cascade="all, delete-orphan"
    )


class Reseau(Base):
    """Réseau IP au format CIDR (ex. 172.25.72.0/24)."""

    __tablename__ = "reseaux"

    id: Mapped[int] = mapped_column(primary_key=True)
    valeur: Mapped[str] = mapped_column(String(45), unique=True, index=True)

    filiales: Mapped[list["ReseauFiliale"]] = relationship(
        back_populates="reseau", cascade="all, delete-orphan"
    )


class ReseauFiliale(Base):
    """Rattachement réseau → filiale (table de liaison)."""

    __tablename__ = "reseau_filiale"
    __table_args__ = (UniqueConstraint("id_reseau", "id_filiale", name="uq_reseau_filiale"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    id_reseau: Mapped[int] = mapped_column(
        ForeignKey("reseaux.id", ondelete="CASCADE"), index=True
    )
    id_filiale: Mapped[int] = mapped_column(
        ForeignKey("filiales.id", ondelete="CASCADE"), index=True
    )

    reseau: Mapped[Reseau] = relationship(back_populates="filiales")
    filiale: Mapped[Filiale] = relationship(back_populates="reseaux")
