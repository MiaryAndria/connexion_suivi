"""Comptes de démonstration.

Usage :
    python -m scripts.seed            # crée les comptes si la table est vide
    python -m scripts.seed --force    # purge les comptes puis les recrée
"""

from __future__ import annotations

import argparse

from sqlalchemy import func, select, text

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.enums import Role
from app.models.user import User

USERS = [
    {
        "email": "admin@zital.mg",
        "full_name": "Administrateur FAI",
        "password": "Admin@1234",
        "role": Role.admin,
    },
    {
        "email": "lecteur@zital.mg",
        "full_name": "Lecteur FAI",
        "password": "Zital@1234",
        "role": Role.lecteur,
    },
]


def seed(force: bool = False) -> None:
    with SessionLocal() as db:
        if force:
            db.execute(
                text("TRUNCATE TABLE refresh_tokens, users RESTART IDENTITY CASCADE")
            )
            db.commit()
        elif (db.scalar(select(func.count(User.id))) or 0) > 0:
            print("Comptes déjà présents. Utilise --force pour réinitialiser.")
            return

        for item in USERS:
            db.add(
                User(
                    email=item["email"],
                    full_name=item["full_name"],
                    hashed_password=hash_password(item["password"]),
                    role=item["role"],
                )
            )
        db.commit()

        print("Comptes créés :")
        print("  admin@zital.mg   / Admin@1234  (admin)")
        print("  lecteur@zital.mg / Zital@1234  (lecteur)")


def main() -> None:
    parser = argparse.ArgumentParser(description="Crée les comptes de démonstration.")
    parser.add_argument("--force", action="store_true", help="Purge les comptes existants.")
    args = parser.parse_args()
    seed(force=args.force)


if __name__ == "__main__":
    main()
