from __future__ import annotations

import enum


class Role(str, enum.Enum):
    admin = "admin"
    lecteur = "lecteur"


ALL_ROLES = tuple(role.value for role in Role)
