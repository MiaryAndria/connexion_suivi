from __future__ import annotations

import re

from pydantic import BaseModel, Field, field_validator

HEX_COLOR = re.compile(r"^#[0-9A-Fa-f]{6}$")


class ElasticConfig(BaseModel):
    url: str
    api_key_set: bool
    api_key_masked: str | None
    index_traffic: str
    index_urls: str
    index_devices: str
    timestamp_field: str
    link_field: str
    filiale_field: str
    in_field: str
    out_field: str
    url_field: str
    device_field: str
    ip_field: str
    hostname_field: str
    src_interface_field: str
    segment_internal_only: bool
    timeout_seconds: float
    verify_ssl: bool
    demo_fallback: bool


class SyncConfig(BaseModel):
    refresh_interval_seconds: int


class SegmentRule(BaseModel):
    """Une filiale = une règle de filtrage (conditions combinées avec ET)."""

    name: str = Field(default="", max_length=80)
    firewall: str = Field(default="", max_length=120)
    interface: str = Field(default="", max_length=120)
    subnet: str = Field(default="", max_length=80)


class LabelMapping(BaseModel):
    link: dict[str, str] = Field(default_factory=dict)
    filiale: dict[str, str] = Field(default_factory=dict)
    segments: list[SegmentRule] = Field(default_factory=list)
    # Couleur de courbe par sortie (clé = libellé affiché, ex. "Orange").
    link_colors: dict[str, str] = Field(default_factory=dict)

    @field_validator("link_colors")
    @classmethod
    def _validate_colors(cls, value: dict[str, str]) -> dict[str, str]:
        for label, color in value.items():
            if not HEX_COLOR.match(color or ""):
                raise ValueError(
                    f"Couleur invalide pour « {label} » : format attendu #RRGGBB."
                )
        return value


class SettingsRead(BaseModel):
    elastic: ElasticConfig
    sync: SyncConfig
    labels: LabelMapping


class SettingsUpdate(BaseModel):
    es_url: str | None = Field(default=None, max_length=200)
    es_api_key: str | None = Field(default=None, max_length=400)
    es_index_traffic: str | None = Field(default=None, max_length=120)
    es_index_urls: str | None = Field(default=None, max_length=120)
    es_index_devices: str | None = Field(default=None, max_length=120)
    es_timestamp_field: str | None = Field(default=None, max_length=80)
    es_link_field: str | None = Field(default=None, max_length=80)
    es_filiale_field: str | None = Field(default=None, max_length=80)
    es_in_field: str | None = Field(default=None, max_length=80)
    es_out_field: str | None = Field(default=None, max_length=80)
    es_url_field: str | None = Field(default=None, max_length=80)
    es_device_field: str | None = Field(default=None, max_length=80)
    es_ip_field: str | None = Field(default=None, max_length=80)
    es_hostname_field: str | None = Field(default=None, max_length=80)
    es_src_interface_field: str | None = Field(default=None, max_length=80)
    es_segment_internal_only: bool | None = None
    es_timeout_seconds: float | None = Field(default=None, ge=1, le=60)
    es_verify_ssl: bool | None = None
    es_demo_fallback: bool | None = None
    refresh_interval_seconds: int | None = Field(default=None, ge=5, le=300)
    label_mapping: LabelMapping | None = None

    @field_validator("es_url")
    @classmethod
    def _validate_url(cls, value: str | None) -> str | None:
        if value is None:
            return value
        candidate = value.strip()
        if not candidate.startswith(("http://", "https://")):
            raise ValueError("L'URL doit commencer par http:// ou https://")
        return candidate.rstrip("/")


class PublicSettings(BaseModel):
    refresh_interval_seconds: int


class ElasticCheckResult(BaseModel):
    ok: bool
    message: str
    details: list[str] = Field(default_factory=list)


class DiscoverItem(BaseModel):
    value: str
    gb: float = 0.0


class DiscoverResult(BaseModel):
    source: str
    firewalls: list[DiscoverItem] = Field(default_factory=list)
    interfaces: list[DiscoverItem] = Field(default_factory=list)
    subnets: list[DiscoverItem] = Field(default_factory=list)
