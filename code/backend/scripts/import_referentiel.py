"""Importe `reseaux_filiales.csv` dans le référentiel filiale ↔ réseau.

Les IP des équipements ne sont pas importées : elles sont lues dans
Elasticsearch. Seuls les réseaux (/24) et leurs filiales sont stockés.

Idempotent : relancer le script met à jour ce qui existe sans créer de doublon.

    python -m scripts.import_referentiel
    python -m scripts.import_referentiel --csv C:/chemin/reseaux_filiales.csv
    python -m scripts.import_referentiel --reset   # vide le référentiel d'abord
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import delete, select

from app.db.session import SessionLocal
from app.models.referential import Filiale, Reseau, ReseauFiliale
from app.services.filiale_service import csv_path, net24, read_csv


def get_or_create(db, model, **filters):
    instance = db.scalars(select(model).filter_by(**filters)).first()
    if instance is not None:
        return instance, False
    instance = model(**filters)
    db.add(instance)
    db.flush()
    return instance, True


def reset(db) -> None:
    for model in (ReseauFiliale, Reseau, Filiale):
        db.execute(delete(model))
    db.commit()


def import_rows(db, names: list[str], pairs: list[tuple[str, str]]) -> dict:
    stats = {"filiales": 0, "reseaux": 0, "liens": 0}

    filiales: dict[str, Filiale] = {}
    for name in names:
        filiale, created = get_or_create(db, Filiale, nom=name)
        filiales[name] = filiale
        stats["filiales"] += int(created)

    reseaux: dict[str, Reseau] = {}
    seen: set[tuple[int, int]] = set()

    for name, ip in pairs:
        net = net24(ip)
        if not net:
            continue
        if net not in reseaux:
            reseau, created = get_or_create(db, Reseau, valeur=net)
            reseaux[net] = reseau
            stats["reseaux"] += int(created)

        pair = (reseaux[net].id, filiales[name].id)
        if pair in seen:
            continue
        seen.add(pair)
        link = db.scalars(
            select(ReseauFiliale).filter_by(id_reseau=pair[0], id_filiale=pair[1])
        ).first()
        if link is None:
            db.add(ReseauFiliale(id_reseau=pair[0], id_filiale=pair[1]))
            stats["liens"] += 1

    db.commit()
    return stats


def main() -> int:
    parser = argparse.ArgumentParser(description="Importe le référentiel des filiales.")
    parser.add_argument("--csv", type=Path, default=None, help="Fichier source.")
    parser.add_argument("--reset", action="store_true", help="Vide le référentiel avant import.")
    args = parser.parse_args()

    source = args.csv or csv_path()
    if not source.exists():
        print(f"Fichier introuvable : {source}")
        return 1

    names, pairs = read_csv(source)
    print(f"Lecture de {source.name} : {len(names)} filiales, {len(pairs)} lignes")

    with SessionLocal() as db:
        if args.reset:
            reset(db)
            print("Référentiel vidé.")
        stats = import_rows(db, names, pairs)

    print(
        "Import terminé : "
        f"{stats['filiales']} filiale(s), {stats['reseaux']} réseau(x) créés ; "
        f"{stats['liens']} lien(s) filiale-réseau."
    )
    print("Les IP des équipements restent lues dans Elasticsearch.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
