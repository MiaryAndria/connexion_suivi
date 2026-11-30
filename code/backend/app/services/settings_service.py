"""Paramètres d'exécution : .env + surcharges enregistrées en base (backoffice)."""

from __future__ import annotations

import json
import logging
import time

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import SessionLocal
from app.models.setting import AppSetting
from app.schemas.settings import (
    ElasticConfig,
    LabelMapping,
    PublicSettings,
    SettingsRead,
    SettingsUpdate,
    SyncConfig,
)

logger = logging.getLogger("dsi_infra.settings")

CACHE_TTL_SECONDS = 5.0
_cache: dict = {"at": 0.0, "values": None}

# Correspondances par défaut : les ports Fortinet vers les sorties opérateurs.
DEFAULT_LABEL_MAPPING = {
    "link": {
        "port1": "SFI",
        "port2": "YAS",
        "port3": "Orange",
        "port16": "Starlink",
        "VPN*": "VPN",
    },
    "filiale": {
        "P260303-SFI-FLO-VHR-FW": "SFI",
    },
    # Découpage des filiales : une règle = un nom + conditions combinées (ET).
    # Les champs vides sont ignorés ; une règle sans condition n'est jamais utilisée.
    "segments": [],
    # Couleur de la courbe par sortie (modifiable dans le backoffice).
    "link_colors": {
        "SFI": "#2563EB",
        "YAS": "#16A34A",
        "Orange": "#F97316",
        "Starlink": "#DB2777",
        "VPN": "#8B5CF6",
        "Autres": "#64748B",
    },
}


def env_defaults() -> dict:
    return {
        "es_url": settings.es_url,
        "es_api_key": settings.es_api_key,
        "es_index_traffic": settings.es_index_traffic,
        "es_index_urls": settings.es_index_urls,
        "es_index_devices": settings.es_index_devices,
        "es_timestamp_field": settings.es_timestamp_field,
        "es_link_field": settings.es_link_field,
        "es_filiale_field": settings.es_filiale_field,
        "es_in_field": settings.es_in_field,
        "es_out_field": settings.es_out_field,
        "es_url_field": settings.es_url_field,
        "es_device_field": settings.es_device_field,
        "es_ip_field": settings.es_ip_field,
        "es_hostname_field": settings.es_hostname_field,
        "es_src_interface_field": settings.es_src_interface_field,
        "es_type_field": settings.es_type_field,
        "es_segment_internal_only": bool(settings.es_segment_internal_only),
        "es_timeout_seconds": float(settings.es_timeout_seconds),
        "es_verify_ssl": bool(settings.es_verify_ssl),
        "es_demo_fallback": bool(settings.es_demo_fallback),
        "refresh_interval_seconds": int(settings.refresh_interval_seconds),
        "label_mapping": json.loads(json.dumps(DEFAULT_LABEL_MAPPING)),
    }


def _coerce(key: str, raw: str):
    default = env_defaults().get(key)
    if key == "label_mapping":
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            return default
        if not isinstance(parsed, dict):
            return default
        parsed.setdefault("link", {})
        parsed.setdefault("filiale", {})
        segments = parsed.get("segments")
        parsed["segments"] = segments if isinstance(segments, list) else []
        colors = parsed.get("link_colors")
        parsed["link_colors"] = colors if isinstance(colors, dict) else {}
        return parsed
    if isinstance(default, bool):
        return raw.lower() in {"1", "true", "yes", "on"}
    if isinstance(default, int) and not isinstance(default, bool):
        return int(float(raw))
    if isinstance(default, float):
        return float(raw)
    return raw


def _load_overrides() -> dict:
    """En environnement de test, on ignore la base pour rester déterministe."""
    if settings.env.lower() == "test":
        return {}
    overrides: dict = {}
    try:
        with SessionLocal() as db:
            for row in db.scalars(select(AppSetting)).all():
                overrides[row.key] = _coerce(row.key, row.value)
    except Exception as exc:  # table absente, base indisponible…
        logger.debug("Paramètres en base illisibles : %s", exc)
    return overrides


def runtime_config(force: bool = False) -> dict:
    now = time.monotonic()
    if not force and _cache["values"] is not None and now - _cache["at"] < CACHE_TTL_SECONDS:
        return _cache["values"]

    values = env_defaults()
    values.update(_load_overrides())
    _cache["values"] = values
    _cache["at"] = now
    return values


def invalidate_cache() -> None:
    _cache["values"] = None
    _cache["at"] = 0.0


def _mask(key: str) -> str | None:
    if not key:
        return None
    if len(key) <= 8:
        return "••••"
    return f"••••{key[-4:]}"


def _to_read(values: dict) -> SettingsRead:
    return SettingsRead(
        elastic=ElasticConfig(
            url=values["es_url"],
            api_key_set=bool(values["es_api_key"]),
            api_key_masked=_mask(values["es_api_key"]),
            index_traffic=values["es_index_traffic"],
            index_urls=values["es_index_urls"],
            index_devices=values["es_index_devices"],
            timestamp_field=values["es_timestamp_field"],
            link_field=values["es_link_field"],
            filiale_field=values["es_filiale_field"],
            in_field=values["es_in_field"],
            out_field=values["es_out_field"],
            url_field=values["es_url_field"],
            device_field=values["es_device_field"],
            ip_field=values["es_ip_field"],
            hostname_field=values["es_hostname_field"],
            src_interface_field=values["es_src_interface_field"],
            segment_internal_only=values["es_segment_internal_only"],
            timeout_seconds=values["es_timeout_seconds"],
            verify_ssl=values["es_verify_ssl"],
            demo_fallback=values["es_demo_fallback"],
        ),
        sync=SyncConfig(refresh_interval_seconds=values["refresh_interval_seconds"]),
        labels=LabelMapping(**values["label_mapping"]),
    )


def get_settings(db: Session) -> SettingsRead:
    return _to_read(runtime_config(force=True))


def public_settings(db: Session) -> PublicSettings:
    values = runtime_config()
    return PublicSettings(refresh_interval_seconds=values["refresh_interval_seconds"])


def _upsert(db: Session, key: str, value: object) -> None:
    if isinstance(value, (dict, list)):
        raw = json.dumps(value, ensure_ascii=False)
    elif isinstance(value, bool):
        raw = "true" if value else "false"
    else:
        raw = str(value)

    row = db.get(AppSetting, key)
    if row is None:
        db.add(AppSetting(key=key, value=raw))
    else:
        row.value = raw


def update_settings(db: Session, payload: SettingsUpdate) -> SettingsRead:
    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        if value is None:
            continue
        if key == "es_api_key" and value == "":
            continue  # champ vide = conserver la clé actuelle
        _upsert(db, key, value)
    db.commit()
    invalidate_cache()
    return _to_read(runtime_config(force=True))


def _collect_fields(properties: dict, prefix: str = "") -> set[str]:
    """Liste les chemins indexables d'un mapping (champs et sous-champs .keyword)."""
    fields: set[str] = set()
    for name, definition in (properties or {}).items():
        path = f"{prefix}{name}"
        fields.add(path)
        for sub in definition.get("fields") or {}:
            fields.add(f"{path}.{sub}")
        if definition.get("properties"):
            fields |= _collect_fields(definition["properties"], f"{path}.")
    return fields


def _index_fields(client: httpx.Client, pattern: str) -> tuple[list[str], set[str]]:
    response = client.get(f"/{pattern}/_mapping")
    response.raise_for_status()
    payload = response.json()
    indices: list[str] = []
    fields: set[str] = set()
    for index, body in payload.items():
        indices.append(index)
        properties = (body.get("mappings") or {}).get("properties") or {}
        fields |= _collect_fields(properties)
    return indices, fields


def check_elasticsearch(
    overrides: SettingsUpdate | None = None,
) -> tuple[bool, str, list[str]]:
    """Teste la connexion, la résolution des index et l'existence des champs.

    Les valeurs non enregistrées du formulaire peuvent être testées : elles
    surchargent la configuration le temps du contrôle.
    """
    values = dict(runtime_config(force=True))
    if overrides is not None:
        for key, value in overrides.model_dump(exclude_unset=True).items():
            if value is None:
                continue
            if key == "es_api_key" and value == "":
                continue
            values[key] = value

    if not values["es_url"]:
        return False, "Aucune URL Elasticsearch n'est configurée.", []

    headers = (
        {"Authorization": f"ApiKey {values['es_api_key']}"} if values["es_api_key"] else {}
    )
    try:
        with httpx.Client(
            base_url=values["es_url"].rstrip("/"),
            timeout=min(float(values["es_timeout_seconds"]), 10.0),
            headers=headers,
            verify=bool(values["es_verify_ssl"]),
        ) as client:
            health = client.get("/_cluster/health")
            health.raise_for_status()
            health_data = health.json()
            details = [
                f"Cluster « {health_data.get('cluster_name', '?')} » — "
                f"statut {health_data.get('status', '?')}"
            ]

            checks = [
                (
                    "trafic",
                    values["es_index_traffic"],
                    {
                        "horodatage": values["es_timestamp_field"],
                        "sortie": values["es_link_field"],
                        "filiale": values["es_filiale_field"],
                        "entrant": values["es_in_field"],
                        "sortant": values["es_out_field"],
                    },
                ),
                (
                    "URL",
                    values["es_index_urls"],
                    {
                        "horodatage": values["es_timestamp_field"],
                        "URL": values["es_url_field"],
                    },
                ),
                (
                    "équipements",
                    values["es_index_devices"],
                    {
                        "horodatage": values["es_timestamp_field"],
                        "équipement": values["es_device_field"],
                    },
                ),
            ]

            problems: list[str] = []
            reported: set[str] = set()
            for label, pattern, required in checks:
                try:
                    indices, fields = _index_fields(client, pattern)
                except httpx.HTTPError:
                    problems.append(f"Aucun index ne correspond à « {pattern} » ({label}).")
                    continue

                if not indices:
                    problems.append(f"Aucun index ne correspond à « {pattern} » ({label}).")
                    continue

                if pattern not in reported:
                    reported.add(pattern)
                    details.append(
                        f"{len(indices)} index « {pattern} » "
                        f"(ex. {', '.join(indices[:3])})"
                    )
                missing = [
                    f"{role} = {field}"
                    for role, field in required.items()
                    if field not in fields
                ]
                if missing:
                    problems.append(
                        f"Champs absents dans « {pattern} » : {', '.join(missing)}."
                    )

            if problems:
                return (
                    False,
                    "Connexion établie, mais la configuration Elasticsearch est incomplète.",
                    details + problems,
                )
            return (
                True,
                "Connexion OK — index résolus et champs conformes.",
                details,
            )
    except Exception as exc:
        message = str(exc)
        if "CERTIFICATE_VERIFY_FAILED" in message or "certificate verify failed" in message.lower():
            return (
                False,
                "Certificat TLS refusé. Le cluster utilise probablement un certificat "
                "auto-signé : ajoutez ES_VERIFY_SSL=false dans code/backend/.env puis "
                "redémarrez l'API.",
                [],
            )
        return False, f"Connexion impossible à {values['es_url']} : {exc}", []
