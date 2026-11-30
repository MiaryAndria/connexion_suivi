"""Référentiel des réseaux par filiale.

La base ne stocke que le découpage `filiale ↔ réseau` (`filiales`, `reseaux`,
`reseau_filiale`). Les IP des équipements ne sont pas stockées : elles sont
lues à la volée dans Elasticsearch, filtrées par les réseaux de la filiale.

Le fichier `reseaux_filiales.csv` sert à alimenter ces tables
(`python -m scripts.import_referentiel`) et de repli si la base est vide.
"""

from __future__ import annotations

import csv
import logging
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

logger = logging.getLogger("dsi_infra.filiales")

# Filiales du fichier ERP qui ne doivent pas apparaître comme sites :
# postes nomades, entrées de test et libellés qui ne sont pas des sites.
EXCLUDED = {
    "Chrome_Book",
    "technique",
    "organisation de base",
    "Facturation",
    "LockVersionChrome",
    "Test",
    "ZITAL_CO",
    "HYD",
    "CSM",
    "Floribis Ivato",
    "SEER",
    "SIDEXAM",
}

# Fusion des graphies : le nom à gauche devient le nom à droite.
ALIASES = {
    "Propain": "PROPAIN",
    "PROPAIN": "PROPAIN",
}


def canonical(name: str) -> str:
    """Nom de filiale normalisé (fusion des graphies connues)."""
    return ALIASES.get(name, name)


def csv_path() -> Path:
    """Emplacement du fichier source, surchargeable par .env."""
    from app.core.config import settings

    configured = getattr(settings, "filiales_csv_path", "") or ""
    if configured:
        return Path(configured).expanduser()
    return Path(__file__).resolve().parents[4] / "reseaux_filiales.csv"


def net24(ip: str) -> str | None:
    parts = ip.split(".")
    if len(parts) != 4 or not all(part.isdigit() for part in parts):
        return None
    return ".".join(parts[:3]) + ".0/24"


class Referentiel:
    """Découpage filiale → réseaux ; aucun stockage d'IP."""

    def __init__(self, names: list[str], nets: dict[str, str], source: str = "base"):
        self.names = names
        self.nets = nets
        self.source = source

    def networks_of(self, name: str) -> list[str]:
        return sorted(net for net, owner in self.nets.items() if owner == name)

    def owner_of_net(self, net: str) -> str | None:
        return self.nets.get(net)

    def all_networks(self) -> list[str]:
        return sorted(self.nets)


def read_csv(path: Path) -> tuple[list[str], list[tuple[str, str]]]:
    """Lit le CSV d'exploitation : (filiales, couples filiale/IP)."""
    names: list[str] = []
    rows: list[tuple[str, str]] = []
    with path.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle, delimiter=";"):
            raw_name = (row.get("filiale") or "").strip()
            ip = (row.get("ip") or "").strip()
            if not ip or not raw_name or raw_name in EXCLUDED:
                continue
            name = canonical(raw_name)
            if name not in names:
                names.append(name)
            rows.append((name, ip))
    return names, rows


def build(names: list[str], pairs: list[tuple[str, str]], source: str) -> Referentiel:
    """Attribue chaque /24 à la filiale qui y déclare le plus d'IP."""
    votes: dict[str, Counter] = defaultdict(Counter)
    for name, ip in pairs:
        net = net24(ip)
        if net:
            votes[net][name] += 1

    nets: dict[str, str] = {}
    for net, counter in votes.items():
        ranked = counter.most_common()
        best = ranked[0][1]
        tied = [name for name, count in ranked if count == best]
        nets[net] = min(tied, key=names.index) if len(tied) > 1 else tied[0]

    return Referentiel(list(names), nets, source)


def load_from_db() -> Referentiel | None:
    """Filiales et réseaux lus en base ; None si les tables sont vides."""
    try:
        from sqlalchemy import select

        from app.db.session import SessionLocal
        from app.models.referential import Filiale, Reseau, ReseauFiliale

        with SessionLocal() as db:
            filiales = db.scalars(select(Filiale).order_by(Filiale.id)).all()
            if not filiales:
                return None
            names = [item.nom for item in filiales]

            net_rows = db.execute(
                select(Reseau.valeur, Filiale.nom)
                .join(ReseauFiliale, ReseauFiliale.id_reseau == Reseau.id)
                .join(Filiale, Filiale.id == ReseauFiliale.id_filiale)
            ).all()
    except Exception as exc:  # tables absentes, base indisponible…
        logger.debug("Référentiel en base illisible : %s", exc)
        return None

    ref = Referentiel(names, {value: name for value, name in net_rows}, "base")
    logger.info(
        "Référentiel filiales (base) : %s filiales, %s réseaux",
        len(ref.names), len(ref.nets),
    )
    return ref


@lru_cache(maxsize=1)
def referentiel() -> Referentiel:
    from_db = load_from_db()
    if from_db is not None:
        return from_db

    path = csv_path()
    try:
        names, pairs = read_csv(path)
    except OSError as exc:
        logger.warning("Référentiel des filiales illisible (%s) : %s", path, exc)
        return Referentiel([], {}, "vide")

    ref = build(names, pairs, "csv")
    logger.info(
        "Référentiel filiales (CSV, base vide) : %s filiales, %s réseaux",
        len(ref.names), len(ref.nets),
    )
    return ref


def refresh() -> None:
    """Force la relecture (après un import en base)."""
    referentiel.cache_clear()


def names() -> list[str]:
    return list(referentiel().names)


def networks_of(name: str) -> list[str]:
    return referentiel().networks_of(name)


def es_net_filters() -> dict[str, dict]:
    """Un filtre par /24 du référentiel (quelques dizaines de valeurs)."""
    return {net: {"term": {"source.ip": net}} for net in referentiel().all_networks()}


def unassigned_filter(net_filters: dict[str, dict]) -> dict:
    """Tout ce qui n'entre dans aucun réseau du référentiel."""
    return {
        "bool": {
            "must_not": [
                {"bool": {"should": list(net_filters.values()), "minimum_should_match": 1}}
            ]
        }
    }
