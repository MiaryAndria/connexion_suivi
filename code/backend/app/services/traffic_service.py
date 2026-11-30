from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status

from app.repositories import traffic as traffic_repo
from app.schemas.traffic import (
    FilialeList,
    FilialeRow,
    LinkTotal,
    TopList,
    TopRow,
    TrafficSeries,
    TrafficSummary,
    TrafficTimeseries,
)
from app.services import filiale_service, settings_service

DIRECTIONS = {"in", "out", "total"}
DIMENSIONS = {"link", "filiale"}
MAX_RANGE_DAYS = 31

# Noms d'affichage des interfaces Fortinet : ce sont les seules valeurs qui
# portent l'identité des sites dans les journaux (les tunnels VPN encodent le
# code de la filiale, ex. VPN-SFI-ACSM).
INTERFACE_LABELS = {
    "port13": "Siège — LAN",
    "port5": "Siège — extension",
    "port6": "Site port6",
    "port12": "Lien dédié",
    "lan": "LAN local",
    "root": "Système",
    "ssl.root": "VPN SSL",
    "wan": "WAN",
    "a": "WAN secondaire",
}

# Suffixes des tunnels Fortinet : ils désignent le rôle, pas le site.
VPN_SUFFIXES = ("-remote", "-local", "_remote", "_local")


def display_segment(name: str) -> str:
    """Nom lisible pour une valeur brute d'interface."""
    raw = str(name or "").strip()
    if not raw or raw == traffic_repo.UNASSIGNED:
        return "Non attribué"
    if raw in INTERFACE_LABELS:
        return INTERFACE_LABELS[raw]

    if raw.upper().startswith("VPN"):
        # VPN-SFI-ACSM-RO → "VPN SFI ACSM RO"
        parts = [part for part in raw.replace("_", "-").split("-") if part]
        return " ".join(parts)

    if raw.startswith("port") and raw[4:].isdigit():
        return f"Interface {raw}"
    return raw


def _parse(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "Date invalide (ISO 8601 attendu)."
        ) from None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def resolve_range(
    start: str | None, end: str | None, hours: int | None = None
) -> tuple[datetime, datetime]:
    now = datetime.now(timezone.utc)
    end_dt = _parse(end) or now
    if start:
        start_dt = _parse(start)
    elif hours:
        # Fenêtre glissante : elle suit l'heure courante à chaque rafraîchissement.
        start_dt = end_dt - timedelta(hours=min(hours, MAX_RANGE_DAYS * 24))
    else:
        start_dt = end_dt - timedelta(hours=1)
    if start_dt >= end_dt:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "La date de début doit précéder la fin."
        )
    if end_dt - start_dt > timedelta(days=MAX_RANGE_DAYS):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            f"La plage ne peut pas dépasser {MAX_RANGE_DAYS} jours.",
        )
    return start_dt, end_dt


def resolve_direction(direction: str) -> str:
    if direction not in DIRECTIONS:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "Sens invalide : in, out ou total."
        )
    return direction


def resolve_dimension(dimension: str) -> str:
    if dimension not in DIMENSIONS:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "Dimension invalide : link ou filiale."
        )
    return dimension


def resolve_interval(span: timedelta) -> str:
    """Pas de temps adapté à la largeur de la fenêtre demandée.

    Sur les fenêtres courtes on descend à la minute : c'est ce qui permet de
    lire un pic précis (14 h 26) au lieu d'un point toutes les 5 minutes.
    """
    hours = span.total_seconds() / 3600
    if hours <= 2:
        return "1m"
    if hours <= 6:
        return "5m"
    if hours <= 12:
        return "15m"
    if hours <= 24:
        return "30m"
    if hours <= 48:
        return "1h"
    if hours <= 168:
        return "3h"
    if hours <= 336:
        return "6h"
    if hours <= 720:
        return "12h"
    return "1d"


def _ensure_available(source: str) -> None:
    if source == "elasticsearch":
        return
    if settings_service.runtime_config()["es_demo_fallback"]:
        return
    raise HTTPException(
        status.HTTP_503_SERVICE_UNAVAILABLE,
        "Elasticsearch est indisponible. Vérifiez la configuration dans le backoffice.",
    )


def _label_mapper(mapping: dict[str, str], fallback: str | None = None):
    """Correspondance valeur brute → libellé (exacte, insensible à la casse, `préfixe*`).

    Si un mapping est configuré et que `fallback` est fourni, les valeurs non
    reconnues sont regroupées sous ce libellé (utile pour les sorties).
    """
    exact = {str(key): str(value) for key, value in (mapping or {}).items()}
    lowered = {key.lower(): value for key, value in exact.items()}
    wildcards = sorted(
        ((key[:-1].lower(), value) for key, value in exact.items() if key.endswith("*")),
        key=lambda item: -len(item[0]),
    )

    def apply(raw: object) -> str:
        text = str(raw)
        if text in exact:
            return exact[text]
        low = text.lower()
        if low in lowered:
            return lowered[low]
        for prefix, label in wildcards:
            if low.startswith(prefix):
                return label
        if fallback is not None and exact:
            return fallback
        return text

    return apply


def _merge_points(points: dict[str, list], mapper) -> dict[str, list]:
    merged: dict[str, list] = {}
    for key, values in points.items():
        label = mapper(key)
        if label not in merged:
            merged[label] = list(values)
            continue
        target = merged[label]
        for index, value in enumerate(values):
            if value is None:
                continue
            current = target[index] if index < len(target) else None
            target[index] = (current or 0) + value
    return merged


def _merge_totals(totals: dict[str, float], mapper) -> dict[str, float]:
    merged: dict[str, float] = {}
    for key, value in totals.items():
        label = mapper(key)
        merged[label] = merged.get(label, 0.0) + value
    return merged


def timeseries(
    start: str | None,
    end: str | None,
    direction: str,
    dimension: str = "filiale",
    hours: int | None = None,
) -> TrafficTimeseries:
    start_dt, end_dt = resolve_range(start, end, hours)
    selected = resolve_direction(direction)
    selected_dimension = resolve_dimension(dimension)
    interval = resolve_interval(end_dt - start_dt)

    source, labels, points, _totals = traffic_repo.timeseries(
        start_dt, end_dt, interval, selected, selected_dimension
    )
    _ensure_available(source)

    mapping = settings_service.runtime_config()["label_mapping"].get(selected_dimension, {})
    fallback = "Autres" if selected_dimension == "link" else None
    points = _merge_points(points, _label_mapper(mapping, fallback))

    if selected_dimension == "filiale":
        # Les clés sont des /24 : on les regroupe sous leur filiale.
        ref = filiale_service.referentiel()
        merged: dict[str, list] = {}
        for key, values in points.items():
            owner = ref.nets.get(key) if key in ref.nets else key
            if owner not in merged:
                merged[owner] = list(values)
                continue
            merged[owner] = [
                (a or 0) + (b or 0) if (a or b) else None
                for a, b in zip(merged[owner], values)
            ]
        points = merged

        # Un graphique lisible : les 8 principales filiales, le reste agrégé.
        ranked = sorted(
            points.items(),
            key=lambda item: sum(value or 0 for value in item[1]),
            reverse=True,
        )
        if len(ranked) > 8:
            head, tail = ranked[:8], ranked[8:]
            combined: list = [None] * len(labels)
            for _label, values in tail:
                for index, value in enumerate(values):
                    if value is None:
                        continue
                    current = combined[index]
                    combined[index] = (current or 0) + value
            points = dict(head)
            points["Autres sites"] = combined

    series = []
    colors = settings_service.runtime_config()["label_mapping"].get("link_colors", {})
    for key, values in points.items():
        if selected_dimension == "filiale":
            label, color = traffic_repo.filiale_style(key)
        else:
            label, color = traffic_repo.link_style(key, colors)
        series.append(TrafficSeries(key=key, label=label, color=color, points=values))
    series.sort(key=lambda item: item.label)

    return TrafficTimeseries(
        labels=labels,
        series=series,
        interval=interval,
        dimension=selected_dimension,
        direction=selected,
        source=source,
        start=start_dt.isoformat(),
        end=end_dt.isoformat(),
    )


def summary(
    start: str | None, end: str | None, direction: str, hours: int | None = None
) -> TrafficSummary:
    start_dt, end_dt = resolve_range(start, end, hours)
    selected = resolve_direction(direction)
    interval = resolve_interval(end_dt - start_dt)

    source, _labels, _points, totals = traffic_repo.timeseries(
        start_dt, end_dt, interval, selected, "link"
    )
    _ensure_available(source)

    mapping = settings_service.runtime_config()["label_mapping"].get("link", {})
    colors = settings_service.runtime_config()["label_mapping"].get("link_colors", {})
    totals = _merge_totals(totals, _label_mapper(mapping, "Autres"))

    total_bytes = sum(totals.values()) or 0.0
    links = []
    for key, raw in totals.items():
        label, color = traffic_repo.link_style(key, colors)
        links.append(
            LinkTotal(
                key=key,
                label=label,
                color=color,
                gb=round(raw / 1e9, 2),
                share_pct=round(raw / total_bytes * 100, 1) if total_bytes else 0.0,
            )
        )
    links.sort(key=lambda item: item.gb, reverse=True)

    return TrafficSummary(
        total_gb=round(total_bytes / 1e9, 2),
        links=links,
        source=source,
        start=start_dt.isoformat(),
        end=end_dt.isoformat(),
    )


def filiales(
    start: str | None, end: str | None, direction: str, hours: int | None = None
) -> FilialeList:
    start_dt, end_dt = resolve_range(start, end, hours)
    selected = resolve_direction(direction)

    source, rows = traffic_repo.filiale_totals(start_dt, end_dt, selected)
    _ensure_available(source)

    # Chaque ligne porte déjà le nom exact de la filiale du référentiel CSV.
    descriptions = filiale_service.referentiel()
    items = [
        FilialeRow(
            name=name,
            gb_in=round(gb_in / 1e9, 2),
            gb_out=round(gb_out / 1e9, 2),
            gb_total=round((gb_in + gb_out) / 1e9, 2),
            segment=name,
            rule=f"{len(descriptions.networks_of(name))} réseau(x)",
        )
        for name, gb_in, gb_out in rows
        # Toutes les filiales sont affichées, même sans trafic mesurable.
    ]

    items.sort(key=lambda item: item.gb_total, reverse=True)

    return FilialeList(
        rows=items, source=source, start=start_dt.isoformat(), end=end_dt.isoformat()
    )


def top_filiales(
    start: str | None, end: str | None, direction: str, limit: int
) -> TopList:
    start_dt, end_dt = resolve_range(start, end)
    result = filiales(start_dt.isoformat(), end_dt.isoformat(), direction)
    rows = [
        TopRow(rank=index + 1, name=row.name, gb=row.gb_total)
        for index, row in enumerate(result.rows[:limit])
    ]
    return TopList(
        rows=rows,
        source=result.source,
        limit=limit,
        start=result.start,
        end=result.end,
    )


def top_urls(
    start: str | None, end: str | None, direction: str, limit: int, hours: int | None = None
) -> TopList:
    start_dt, end_dt = resolve_range(start, end, hours)
    selected = resolve_direction(direction)
    source, rows = traffic_repo.top_urls(start_dt, end_dt, selected, limit)
    _ensure_available(source)

    return TopList(
        rows=[
            TopRow(rank=index + 1, name=name, hits=hits, gb=round(raw / 1e9, 2))
            for index, (name, hits, raw) in enumerate(rows)
        ],
        source=source,
        limit=limit,
        start=start_dt.isoformat(),
        end=end_dt.isoformat(),
    )


def top_devices(
    start: str | None,
    end: str | None,
    direction: str,
    limit: int,
    filiales: list[str] | None = None,
    segment: str | None = None,
    interfaces: list[str] | None = None,
    search: str | None = None,
    hours: int | None = None,
) -> TopList:
    start_dt, end_dt = resolve_range(start, end, hours)
    selected = resolve_direction(direction)
    source, rows = traffic_repo.top_devices(
        start_dt, end_dt, selected, limit, filiales, segment, interfaces, search
    )
    _ensure_available(source)

    return TopList(
        rows=[
            TopRow(
                rank=index + 1,
                name=name,
                hits=hits,
                gb=round(raw / 1e9, 2),
                detail=detail,
            )
            for index, (name, hits, raw, detail) in enumerate(rows)
        ],
        source=source,
        limit=limit,
        start=start_dt.isoformat(),
        end=end_dt.isoformat(),
    )
