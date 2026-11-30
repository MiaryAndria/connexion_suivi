from fastapi import APIRouter, Depends, Body, Query
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, require_roles
from app.db.session import get_db
from app.models.enums import Role
from app.models.user import User
from app.repositories import traffic as traffic_repo
from app.schemas.settings import (
    DiscoverResult,
    ElasticCheckResult,
    PublicSettings,
    SettingsRead,
    SettingsUpdate,
)
from app.services import settings_service

router = APIRouter(prefix="/settings", tags=["Paramètres"])


@router.get("/public", response_model=PublicSettings)
def public_settings(
    db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> PublicSettings:
    return settings_service.public_settings(db)


@router.get("", response_model=SettingsRead)
def get_settings(
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(Role.admin)),
) -> SettingsRead:
    return settings_service.get_settings(db)


@router.put("", response_model=SettingsRead)
def update_settings(
    payload: SettingsUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(Role.admin)),
) -> SettingsRead:
    return settings_service.update_settings(db, payload)


@router.post("/check-elasticsearch", response_model=ElasticCheckResult)
def check_elasticsearch(
    payload: SettingsUpdate | None = None,
    user: User = Depends(require_roles(Role.admin)),
) -> ElasticCheckResult:
    ok, message, details = settings_service.check_elasticsearch(payload)
    return ElasticCheckResult(ok=ok, message=message, details=details)


@router.get("/discover", response_model=DiscoverResult)
def discover(
    days: int = Query(default=2, ge=1, le=7),
    user: User = Depends(require_roles(Role.admin)),
) -> DiscoverResult:
    """Pare-feux, interfaces et sous-réseaux réellement présents dans Elasticsearch."""
    return DiscoverResult(**traffic_repo.discover_segments(days))
