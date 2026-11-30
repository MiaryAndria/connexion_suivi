"""Réinitialisation complète de la base : schéma + données de démonstration.

Usage :
    python -m scripts.reset_db
"""

from __future__ import annotations

import pathlib

from alembic import command
from alembic.config import Config
from sqlalchemy import text

from app.db.session import engine
from scripts.seed import seed

BASE_DIR = pathlib.Path(__file__).resolve().parents[1]


def main() -> None:
    print("1/3 — Suppression du schéma public…")
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
        connection.execute(text("GRANT ALL ON SCHEMA public TO CURRENT_USER"))
        connection.execute(text("GRANT USAGE ON SCHEMA public TO PUBLIC"))

    print("2/3 — Application des migrations Alembic…")
    config = Config(str(BASE_DIR / "alembic.ini"))
    command.upgrade(config, "head")

    print("3/3 — Insertion des données de démonstration…")
    seed(force=False)

    print("Base réinitialisée.")


if __name__ == "__main__":
    main()
