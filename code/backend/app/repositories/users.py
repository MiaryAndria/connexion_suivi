from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.enums import Role
from app.models.user import RefreshToken, User


def get_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(func.lower(User.email) == email.lower()))


def get(db: Session, user_id: int) -> User | None:
    return db.get(User, user_id)


def create_user(
    db: Session, *, email: str, full_name: str, hashed_password: str, role
) -> User:
    user = User(
        email=email.lower(),
        full_name=full_name,
        hashed_password=hashed_password,
        role=role,
    )
    db.add(user)
    db.flush()
    return user


def save(db: Session, user: User) -> User:
    db.add(user)
    db.flush()
    return user


def store_refresh_token(
    db: Session, user_id: int, token_hash: str, expires_at: datetime
) -> RefreshToken:
    token = RefreshToken(user_id=user_id, token_hash=token_hash, expires_at=expires_at)
    db.add(token)
    db.flush()
    return token


def purge_expired_tokens(db: Session, user_id: int | None = None) -> int:
    """Supprime les jetons expirés ou révoqués.

    Sans ce nettoyage, la table grossit indéfiniment : chaque connexion et
    chaque rotation en ajoute une ligne, jamais supprimée.
    """
    now = datetime.now(timezone.utc)
    stmt = select(RefreshToken).where(
        (RefreshToken.expires_at <= now) | (RefreshToken.revoked_at.isnot(None))
    )
    if user_id is not None:
        stmt = stmt.where(RefreshToken.user_id == user_id)

    tokens = db.scalars(stmt).all()
    for token in tokens:
        db.delete(token)
    if tokens:
        db.flush()
    return len(tokens)


def get_refresh_token(db: Session, token_hash: str) -> RefreshToken | None:
    return db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash))


def revoke_refresh_token(db: Session, token: RefreshToken) -> None:
    if token.revoked_at is None:
        token.revoked_at = datetime.now(timezone.utc)
        db.add(token)


def list_all(db: Session) -> list[User]:
    return list(db.scalars(select(User).order_by(func.lower(User.email))))


def count_active_admins(db: Session, exclude_id: int | None = None) -> int:
    """Nombre d'administrateurs actifs (sert à éviter de se verrouiller dehors)."""
    stmt = select(func.count(User.id)).where(
        User.role == Role.admin, User.is_active.is_(True)
    )
    if exclude_id is not None:
        stmt = stmt.where(User.id != exclude_id)
    return db.scalar(stmt) or 0


def revoke_all_tokens(db: Session, user_id: int) -> None:
    """Invalide les sessions ouvertes (après changement de mot de passe)."""
    now = datetime.now(timezone.utc)
    tokens = db.scalars(
        select(RefreshToken).where(
            RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None)
        )
    ).all()
    for token in tokens:
        token.revoked_at = now
        db.add(token)


def delete_user(db: Session, user: User) -> None:
    """Supprime un compte ; ses jetons de session partent en cascade."""
    db.delete(user)
