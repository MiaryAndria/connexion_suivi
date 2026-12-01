from __future__ import annotations

from datetime import datetime, timezone

from fastapi import HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.security import (
    CREDENTIALS_ERROR,
    create_access_token,
    generate_refresh_token,
    hash_refresh_token,
    hash_password,
    verify_password,
)
from app.models.enums import Role
from app.models.user import User
from app.repositories import users as users_repo
from app.schemas.auth import RegisterRequest


def client_meta(request: Request) -> tuple[str | None, str | None]:
    forwarded = request.headers.get("x-forwarded-for")
    ip = (
        forwarded.split(",")[0].strip()
        if forwarded
        else (request.client.host if request.client else None)
    )
    return ip, request.headers.get("user-agent")


def _issue_session(db: Session, user: User) -> tuple[str, str, int]:
    # Purge opportuniste : évite que la table des jetons grossisse sans fin.
    users_repo.purge_expired_tokens(db, user.id)
    access, expires_in = create_access_token(user.id, user.role.value)
    raw_refresh, digest, expires_at = generate_refresh_token()
    users_repo.store_refresh_token(db, user.id, digest, expires_at)
    return access, raw_refresh, expires_in


def login(db: Session, *, email: str, password: str) -> tuple[str, str, int, User]:
    user = users_repo.get_by_email(db, email)
    if user is None or not verify_password(password, user.hashed_password):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, CREDENTIALS_ERROR)

    if not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ce compte est désactivé.")

    user.last_login_at = datetime.now(timezone.utc)
    users_repo.save(db, user)
    access, refresh, expires_in = _issue_session(db, user)
    db.commit()
    return access, refresh, expires_in, user


def register(db: Session, payload: RegisterRequest) -> tuple[str, str, int, User]:
    if users_repo.get_by_email(db, payload.email):
        raise HTTPException(status.HTTP_409_CONFLICT, "Cet email est déjà utilisé.")

    user = users_repo.create_user(
        db,
        email=payload.email,
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        role=Role.lecteur,
    )
    access, refresh, expires_in = _issue_session(db, user)
    db.commit()
    return access, refresh, expires_in, user


def refresh_session(db: Session, raw_token: str) -> tuple[str, str, int, User]:
    token = users_repo.get_refresh_token(db, hash_refresh_token(raw_token))
    now = datetime.now(timezone.utc)

    if token is None or token.revoked_at is not None or token.expires_at <= now:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session expirée.")

    user = users_repo.get(db, token.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session invalide.")

    users_repo.revoke_refresh_token(db, token)
    access, new_refresh, expires_in = _issue_session(db, user)
    db.commit()
    return access, new_refresh, expires_in, user


def logout(db: Session, raw_token: str | None) -> None:
    if raw_token:
        token = users_repo.get_refresh_token(db, hash_refresh_token(raw_token))
        if token is not None:
            users_repo.revoke_refresh_token(db, token)
    db.commit()


# ---------------------------------------------------------------------------
# Gestion des comptes (administrateur)
# ---------------------------------------------------------------------------
def list_users(db: Session) -> list[User]:
    return users_repo.list_all(db)


def _ensure_not_last_admin(db: Session, user: User) -> None:
    """Empêche de retirer le dernier administrateur actif.

    Sans cette garde, un admin pourrait se rétrograder ou se désactiver et
    personne ne pourrait plus accéder au backoffice.
    """
    if users_repo.count_active_admins(db, exclude_id=user.id) == 0:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Impossible : c'est le dernier administrateur actif.",
        )


def update_user(
    db: Session,
    user_id: int,
    *,
    full_name: str | None = None,
    role: Role | None = None,
    is_active: bool | None = None,
) -> User:
    user = users_repo.get(db, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Compte introuvable.")

    loses_admin = (role is not None and role != Role.admin and user.role == Role.admin) or (
        is_active is False and user.is_active and user.role == Role.admin
    )
    if loses_admin:
        _ensure_not_last_admin(db, user)

    if full_name is not None:
        user.full_name = full_name
    if role is not None:
        user.role = role
    if is_active is not None:
        user.is_active = is_active
        if is_active is False:
            # Une désactivation coupe aussi les sessions ouvertes.
            users_repo.revoke_all_tokens(db, user.id)

    users_repo.save(db, user)
    db.commit()
    return user


def reset_password(db: Session, user_id: int, new_password: str) -> User:
    """Réinitialisation par un administrateur, sans connaître l'ancien."""
    user = users_repo.get(db, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Compte introuvable.")

    user.hashed_password = hash_password(new_password)
    users_repo.save(db, user)
    # Les sessions ouvertes doivent être renouvelées avec le nouveau secret.
    users_repo.revoke_all_tokens(db, user.id)
    db.commit()
    return user


def change_own_password(
    db: Session, user: User, current_password: str, new_password: str
) -> None:
    if not verify_password(current_password, user.hashed_password):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Le mot de passe actuel est incorrect."
        )

    user.hashed_password = hash_password(new_password)
    users_repo.save(db, user)
    # On garde la session courante en vie, on coupe les autres.
    users_repo.revoke_all_tokens(db, user.id)
    db.commit()


def delete_user(db: Session, user_id: int, *, current_user: User) -> None:
    """Supprime un compte.

    Garde-fous :
      - on ne peut pas supprimer son propre compte (perte d'accès immédiate) ;
      - on ne peut pas supprimer le dernier administrateur actif.
    """
    if user_id == current_user.id:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Impossible de supprimer votre propre compte."
        )

    user = users_repo.get(db, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Compte introuvable.")

    if user.role == Role.admin and user.is_active:
        _ensure_not_last_admin(db, user)

    users_repo.delete_user(db, user)
    db.commit()


def get_user(db: Session, user_id: int) -> User:
    user = users_repo.get(db, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Compte introuvable.")
    return user


def update_profile(
    db: Session,
    *,
    admin: User,
    user_id: int,
    admin_password: str,
    full_name: str | None,
    new_password: str | None,
    role: Role | None = None,
) -> User:
    """Modifie un compte depuis sa page dédiée.

    L'administrateur doit confirmer avec SON propre mot de passe. Un
    `new_password` vide laisse le mot de passe du compte inchangé.
    """
    if not verify_password(admin_password, admin.hashed_password):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Votre mot de passe administrateur est incorrect.",
        )

    user = get_user(db, user_id)

    changed = False
    if full_name and full_name != user.full_name:
        user.full_name = full_name
        changed = True

    if role is not None and role != user.role:
        # On ne peut pas retirer les droits du dernier administrateur actif.
        if user.role == Role.admin and user.is_active:
            _ensure_not_last_admin(db, user)
        user.role = role
        changed = True

    password = (new_password or "").strip()
    if password:
        user.hashed_password = hash_password(password)
        users_repo.revoke_all_tokens(db, user.id)
        changed = True

    if not changed:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Aucune modification à enregistrer."
        )

    users_repo.save(db, user)
    db.commit()
    return user
