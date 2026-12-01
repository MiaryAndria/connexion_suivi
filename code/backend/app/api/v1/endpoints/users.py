"""Gestion des comptes : réservée aux administrateurs.

Toutes les routes exigent le rôle `admin`. Un lecteur reçoit 403, y compris en
appelant l'API directement (le masquage de la page côté frontend ne suffit pas).
"""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.deps import require_roles
from app.db.session import get_db
from app.models.enums import Role
from app.models.user import User
from app.schemas.common import Message
from app.schemas.user import PasswordReset, UserAdminRead, UserUpdate
from app.services import auth_service

router = APIRouter(prefix="/users", tags=["Utilisateurs"])

admin_only = require_roles(Role.admin)


@router.get("", response_model=list[UserAdminRead])
def list_users(
    db: Session = Depends(get_db), user: User = Depends(admin_only)
) -> list[UserAdminRead]:
    return [UserAdminRead.model_validate(item) for item in auth_service.list_users(db)]


@router.patch("/{user_id}", response_model=UserAdminRead)
def update_user(
    user_id: int,
    payload: UserUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(admin_only),
) -> UserAdminRead:
    updated = auth_service.update_user(
        db,
        user_id,
        full_name=payload.full_name,
        role=payload.role,
        is_active=payload.is_active,
    )
    return UserAdminRead.model_validate(updated)


@router.post("/{user_id}/password", response_model=Message, status_code=status.HTTP_200_OK)
def reset_password(
    user_id: int,
    payload: PasswordReset,
    db: Session = Depends(get_db),
    user: User = Depends(admin_only),
) -> Message:
    auth_service.reset_password(db, user_id, payload.new_password)
    return Message(detail="Mot de passe réinitialisé.")


@router.delete("/{user_id}", response_model=Message)
def delete_user(
    user_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(admin_only),
) -> Message:
    """Suppression définitive d'un compte (sessions coupées en cascade)."""
    auth_service.delete_user(db, user_id, current_user=user)
    return Message(detail="Compte supprimé.")
