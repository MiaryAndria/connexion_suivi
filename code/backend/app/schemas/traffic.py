from __future__ import annotations

from pydantic import BaseModel, Field


class TrafficSeries(BaseModel):
    key: str
    label: str
    color: str
    points: list[float | None] = Field(default_factory=list)


class TrafficTimeseries(BaseModel):
    labels: list[str] = Field(default_factory=list)
    series: list[TrafficSeries] = Field(default_factory=list)
    unit: str = "Mbps"
    interval: str = "1h"
    dimension: str = "filiale"
    direction: str = "total"
    source: str = "demo"
    start: str = ""
    end: str = ""


class LinkTotal(BaseModel):
    key: str
    label: str
    color: str
    gb: float
    share_pct: float


class TrafficSummary(BaseModel):
    total_gb: float
    links: list[LinkTotal] = Field(default_factory=list)
    source: str = "demo"
    start: str = ""
    end: str = ""


class FilialeRow(BaseModel):
    name: str
    gb_in: float
    gb_out: float
    gb_total: float
    sources: list[str] = Field(default_factory=list)
    segment: str | None = None
    rule: str | None = None


class FilialeList(BaseModel):
    rows: list[FilialeRow] = Field(default_factory=list)
    source: str = "demo"
    start: str = ""
    end: str = ""


class TopRow(BaseModel):
    rank: int
    name: str
    gb: float
    hits: int | None = None
    detail: str | None = None


class TopList(BaseModel):
    rows: list[TopRow] = Field(default_factory=list)
    source: str = "demo"
    limit: int
    start: str = ""
    end: str = ""
