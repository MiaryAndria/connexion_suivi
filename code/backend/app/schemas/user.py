from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.models.enums import Role
from app.schemas.common import ORMModel


class UserRead(ORMModel):
    id: int
    email: EmailStr
    full_name: str
    role: Role
    is_active: bool
    created_at: datetime


class UserAdminRead(UserRead):
    """Fiche complète, réservée à la gestion des comptes."""

    last_login_at: datetime | None = None


class UserUpdate(BaseModel):
    """Modification d'un compte par un administrateur."""

    model_config = ConfigDict(extra="forbid")

    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    role: Role | None = None
    is_active: bool | None = None

    @field_validator("full_name")
    @classmethod
    def _strip(cls, value: str | None) -> str | None:
        return value.strip() if value is not None else None


class PasswordReset(BaseModel):
    """Réinitialisation par un administrateur (pas de mot de passe actuel)."""

    model_config = ConfigDict(extra="forbid")

    new_password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)

    @model_validator(mode="after")
    def _match(self) -> "PasswordReset":
        if self.new_password != self.confirm_password:
            raise ValueError("Les deux mots de passe ne correspondent pas.")
        return self


class PasswordChange(BaseModel):
    """Changement de son propre mot de passe : l'ancien est exigé."""

    model_config = ConfigDict(extra="forbid")

    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)

    @model_validator(mode="after")
    def _match(self) -> "PasswordChange":
        if self.new_password != self.confirm_password:
            raise ValueError("Les deux mots de passe ne correspondent pas.")
        if self.current_password == self.new_password:
            raise ValueError("Le nouveau mot de passe doit être différent de l'actuel.")
        return self


class UserProfileUpdate(BaseModel):
    """Édition d'un compte depuis sa page dédiée.

    `admin_password` est le mot de passe de l'administrateur qui effectue la
    modification : il est exigé pour toute modification, quelle qu'elle soit.
    Un `new_password` vide signifie « conserver le mot de passe actuel ».
    """

    model_config = ConfigDict(extra="forbid")

    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    role: Role | None = None
    new_password: str | None = Field(default=None, max_length=128)
    confirm_password: str | None = Field(default=None, max_length=128)
    admin_password: str = Field(min_length=1, max_length=128)

    @field_validator("full_name")
    @classmethod
    def _strip_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None

    @model_validator(mode="after")
    def _validate_new_password(self) -> "UserProfileUpdate":
        new = (self.new_password or "").strip()
        confirm = (self.confirm_password or "").strip()

        if not new:
            # Vide = on garde le mot de passe existant.
            return self
        if len(new) < 8:
            raise ValueError("Le nouveau mot de passe doit contenir au moins 8 caractères.")
        if new != confirm:
            raise ValueError("Les deux mots de passe ne correspondent pas.")
        return self
