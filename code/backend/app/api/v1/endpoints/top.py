from fastapi import APIRouter, Depends, Query

from app.core.deps import get_current_user
from app.models.user import User
from app.schemas.traffic import TopList
from app.services import traffic_service

router = APIRouter(prefix="/top", tags=["Top consommateurs"])

HOURS = Query(
    default=None,
    ge=1,
    le=744,
    description="Fenêtre glissante en heures (prioritaire sur `from` s'il est absent)",
)


@router.get("/urls", response_model=TopList)
def top_urls(
    date_from: str | None = Query(default=None, alias="from"),
    date_to: str | None = Query(default=None, alias="to"),
    direction: str = Query(default="total", pattern="^(in|out|total)$"),
    limit: int = Query(default=20, ge=1, le=100),
    hours: int | None = HOURS,
    user: User = Depends(get_current_user),
) -> TopList:
    return traffic_service.top_urls(date_from, date_to, direction, limit, hours)


@router.get("/devices", response_model=TopList)
def top_devices(
    date_from: str | None = Query(default=None, alias="from"),
    date_to: str | None = Query(default=None, alias="to"),
    direction: str = Query(default="total", pattern="^(in|out|total)$"),
    limit: int = Query(default=20, ge=1, le=100),
    filiales: str | None = Query(
        default=None, max_length=500, description="Noms de pare-feu séparés par des virgules"
    ),
    segment: str | None = Query(
        default=None, max_length=120, description="Nom de la filiale (règle de découpage)"
    ),
    interfaces: str | None = Query(
        default=None, max_length=600, description="Interfaces d'entrée séparées par des virgules"
    ),
    search: str | None = Query(
        default=None,
        max_length=120,
        description="Recherche libre : adresse IP exacte ou fragment de nom d'appareil",
    ),
    hours: int | None = HOURS,
    user: User = Depends(get_current_user),
) -> TopList:
    selected = (
        [item.strip() for item in filiales.split(",") if item.strip()]
        if filiales
        else None
    )
    ifaces = (
        [item.strip() for item in interfaces.split(",") if item.strip()]
        if interfaces
        else None
    )
    return traffic_service.top_devices(
        date_from, date_to, direction, limit, selected, segment, ifaces, search, hours
    )
