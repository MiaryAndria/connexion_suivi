from __future__ import annotations

from datetime import datetime

from pydantic import EmailStr

from app.models.enums import Role
from app.schemas.common import ORMModel


class UserRead(ORMModel):
    id: int
    email: EmailStr
    full_name: str
    role: Role
    is_active: bool
    created_at: datetime
