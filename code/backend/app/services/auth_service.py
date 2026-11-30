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
