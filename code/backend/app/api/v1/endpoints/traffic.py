from fastapi import APIRouter, Depends, Query

from app.core.deps import get_current_user
from app.models.user import User
from app.schemas.traffic import FilialeList, TopList, TrafficSummary, TrafficTimeseries
from app.services import traffic_service

router = APIRouter(prefix="/traffic", tags=["Trafic"])

HOURS = Query(
    default=None,
    ge=1,
    le=744,
    description="Fenêtre glissante en heures (prioritaire sur `from` s'il est absent)",
)


@router.get("/timeseries", response_model=TrafficTimeseries)
def timeseries(
    date_from: str | None = Query(default=None, alias="from"),
    date_to: str | None = Query(default=None, alias="to"),
    direction: str = Query(default="total", pattern="^(in|out|total)$"),
    dimension: str = Query(default="filiale", pattern="^(link|filiale)$"),
    hours: int | None = HOURS,
    user: User = Depends(get_current_user),
) -> TrafficTimeseries:
    return traffic_service.timeseries(date_from, date_to, direction, dimension, hours)


@router.get("/summary", response_model=TrafficSummary)
def summary(
    date_from: str | None = Query(default=None, alias="from"),
    date_to: str | None = Query(default=None, alias="to"),
    direction: str = Query(default="total", pattern="^(in|out|total)$"),
    hours: int | None = HOURS,
    user: User = Depends(get_current_user),
) -> TrafficSummary:
    return traffic_service.summary(date_from, date_to, direction, hours)


@router.get("/filiales", response_model=FilialeList)
def filiales(
    date_from: str | None = Query(default=None, alias="from"),
    date_to: str | None = Query(default=None, alias="to"),
    direction: str = Query(default="total", pattern="^(in|out|total)$"),
    hours: int | None = HOURS,
    user: User = Depends(get_current_user),
) -> FilialeList:
    return traffic_service.filiales(date_from, date_to, direction, hours)


@router.get("/top", response_model=TopList)
def top(
    date_from: str | None = Query(default=None, alias="from"),
    date_to: str | None = Query(default=None, alias="to"),
    direction: str = Query(default="total", pattern="^(in|out|total)$"),
    limit: int = Query(default=20, ge=1, le=100),
    hours: int | None = HOURS,
    user: User = Depends(get_current_user),
) -> TopList:
    return traffic_service.top_filiales(date_from, date_to, direction, limit)
