"""Adaptateur Elasticsearch + jeu de démonstration.

Aucune métrique n'est stockée en base : tout est agrégé à la volée dans
Elasticsearch. La configuration (URL, clé, index, champs) vient du backoffice ;
si le cluster est indisponible et que le repli démonstration est activé,
on renvoie des données synthétiques déterministes (même forme de réponse).
"""

from __future__ import annotations

import hashlib
import logging
import math
import random
import re
from datetime import datetime, timezone

import httpx

from app.services import filiale_service
from app.services.filiale_service import es_net_filters as fill_nets
from app.services.settings_service import runtime_config

logger = logging.getLogger("dsi_infra.elastic")

referentiel = filiale_service.referentiel


def ref_names(cfg: dict) -> set[str]:
    return set(referentiel().names)

INTERVAL_SECONDS = {
    "1m": 60,
    "5m": 300,
    "15m": 900,
    "30m": 1800,
    "1h": 3600,
    "3h": 10800,
    "6h": 21600,
    "12h": 43200,
    "1d": 86400,
}

IPV4_RE = re.compile(r"^\d{1,3}(?:\.\d{1,3}){3}$")
IP_PREFIX_RE = re.compile(r"^\d{1,3}(?:\.\d{1,3}){0,2}$")
UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-", re.IGNORECASE)

LINK_STYLES: dict[str, tuple[str, str]] = {
    "sfi": ("SFI", "#2563EB"),
    "yas": ("YAS", "#16A34A"),
    "orange": ("Orange", "#F97316"),
    "starlink": ("Starlink", "#DB2777"),
    "vpn": ("VPN", "#8B5CF6"),
}

FILIALE_PALETTE = [
    "#2563EB", "#16A34A", "#F97316", "#7C3AED", "#DC2626",
    "#0891B2", "#CA8A04", "#DB2777", "#4F46E5", "#059669",
]

DEMO_LINK_WEIGHTS = [
    ("port1", 0.38), ("port2", 0.24), ("port3", 0.22),
    ("port16", 0.08), ("VPN-SFI-FLO", 0.08),
]

DEMO_FILIALES = [
    ("Siège Antananarivo", 0.22), ("Datacenter Ivato", 0.18), ("Toamasina", 0.13),
    ("Mahajanga", 0.11), ("Fianarantsoa", 0.10), ("Nosy Be", 0.09),
    ("Toliara", 0.09), ("Antsirabe", 0.08),
]

DEMO_URLS = [
    ("facebook.com", 0.16), ("youtube.com", 0.14), ("google.com", 0.11),
    ("tiktok.com", 0.09), ("whatsapp.net", 0.08), ("instagram.com", 0.06),
    ("netflix.com", 0.05), ("mega.nz", 0.04), ("office.com", 0.04),
    ("microsoft.com", 0.03), ("gmail.com", 0.03), ("linkedin.com", 0.03),
    ("x.com", 0.02), ("wikipedia.org", 0.02), ("cloudflare.com", 0.02),
    ("amazonaws.com", 0.02), ("zoom.us", 0.015), ("telegram.org", 0.015),
    ("yahoo.com", 0.01), ("orange.mg", 0.01), ("moov.mg", 0.01),
    ("telma.mg", 0.01), ("github.com", 0.008), ("speedtest.net", 0.007),
    ("drive.google.com", 0.005),
]

DEMO_DEVICES = [
    ("PC-DSI-012", 0.09), ("AP-SIEGE-03", 0.08), ("SRV-FICHIER-01", 0.07),
    ("PC-TOA-045", 0.06), ("AP-MAJ-02", 0.05), ("PC-FIA-011", 0.05),
    ("SRV-BACKUP-01", 0.04), ("AP-IVATO-07", 0.04), ("PC-NOS-028", 0.04),
    ("PC-TOL-019", 0.03), ("AP-ANT-01", 0.03), ("SRV-ERP-01", 0.03),
    ("PC-SIEGE-102", 0.03), ("PC-SIEGE-077", 0.02), ("AP-TOA-05", 0.02),
    ("PC-MAJ-033", 0.02), ("SRV-MAIL-01", 0.02), ("PC-FIA-054", 0.02),
    ("PC-NOS-009", 0.015), ("AP-TOL-04", 0.015), ("PC-ANT-003", 0.015),
    ("SRV-DNS-01", 0.015), ("PC-IVATO-022", 0.012), ("AP-SIEGE-09", 0.012),
    ("PC-TOA-068", 0.01), ("PC-FIA-087", 0.01), ("SRV-VPN-01", 0.01),
    ("AP-MAJ-06", 0.008), ("PC-NOS-041", 0.008), ("PC-TOL-052", 0.006),
]


# ---------------------------------------------------------------------------
# Utilitaires
# ---------------------------------------------------------------------------
def _headers(cfg: dict) -> dict[str, str]:
    return {"Authorization": f"ApiKey {cfg['es_api_key']}"} if cfg["es_api_key"] else {}


def _search(cfg: dict, index: str, body: dict) -> dict | None:
    if not cfg["es_url"] or not index:
        return None
    try:
        with httpx.Client(
            base_url=cfg["es_url"].rstrip("/"),
            timeout=float(cfg["es_timeout_seconds"]),
            headers=_headers(cfg),
            verify=bool(cfg["es_verify_ssl"]),
        ) as client:
            response = client.post(f"/{index}/_search", json=body)
            response.raise_for_status()
            return response.json()
    except Exception as exc:  # ES injoignable / index absent / mapping différent
        logger.warning("Elasticsearch indisponible (%s) : %s", index, exc)
        return None


def link_style(link: str, colors: dict[str, str] | None = None) -> tuple[str, str]:
    """Libellé et couleur d'une sortie ; la couleur peut venir du backoffice."""
    name = (link or "").strip() or "Autre"
    lowered = name.lower()
    for key, (_label, default_color) in LINK_STYLES.items():
        if key in lowered:
            if colors:
                for label, color in colors.items():
                    if label.lower() == name.lower():
                        return name, color
            return name, default_color
    if colors and name in colors:
        return name, colors[name]
    return name, "#64748B"


# ---------------------------------------------------------------------------
# Découpage en filiales (segments configurables)
# ---------------------------------------------------------------------------
INTERNAL_NETS = ["10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"]


def segment_filter(rule: dict, cfg: dict) -> dict | None:
    """Traduit une règle de filiale en filtre Elasticsearch (conditions ET)."""
    conditions: list[dict] = []

    firewall = str(rule.get("firewall") or "").strip()
    if firewall:
        conditions.append({"term": {cfg["es_filiale_field"]: firewall}})

    interface = str(rule.get("interface") or "").strip()
    if interface:
        if interface.endswith("*"):
            conditions.append(
                {"prefix": {cfg["es_src_interface_field"]: interface[:-1]}}
            )
        else:
            conditions.append({"term": {cfg["es_src_interface_field"]: interface}})

    subnet = str(rule.get("subnet") or "").strip()
    if subnet:
        if subnet == "internal":
            conditions.append(
                {
                    "bool": {
                        "should": [{"term": {cfg["es_ip_field"]: net}} for net in INTERNAL_NETS],
                        "minimum_should_match": 1,
                    }
                }
            )
        else:
            conditions.append({"term": {cfg["es_ip_field"]: subnet}})

    if not conditions:
        return None
    return {"bool": {"filter": conditions}}


def segment_filters(cfg: dict) -> dict[str, dict]:
    """Un filtre par /24 du référentiel des réseaux de filiales."""
    return fill_nets()


def _filiale_totals_by_net(cfg: dict, start: datetime, end: datetime):
    """Totaux par /24 du référentiel (68 filtres, une requête)."""
    net_filters = fill_nets()
    if not net_filters:
        return None

    body = {
        "size": 0,
        "query": {"bool": {"filter": _range_filters(cfg, start, end)}},
        "aggs": {
            "nets": {
                "filters": {"filters": net_filters},
                "aggs": {
                    "in": {"sum": {"field": cfg["es_in_field"]}},
                    "out": {"sum": {"field": cfg["es_out_field"]}},
                },
            }
        },
    }
    return _search(cfg, cfg["es_index_traffic"], body)


UNASSIGNED = "(non attribué)"


def _interface_terms(cfg: dict, size: int = 120) -> dict:
    """Découpage automatique : une filiale par interface d'entrée.

    Les tunnels VPN portent le code du site dans leur nom (VPN-SFI-ACSM…).
    Le bucket `missing` évite de perdre le trafic sans interface.
    """
    return {
        "field": cfg["es_src_interface_field"],
        "size": size,
        "missing": UNASSIGNED,
    }


def traffic_only_filters(cfg: dict) -> list[dict]:
    """Restreint aux sessions de trafic (exclut VPN/SSL/système).

    Les événements `ssl-alert`, `tunnel-stats`… portent des octets mais aucune
    interface : ils gonflaient un bucket « non attribué » plus gros que le
    trafic réel. Leur volume recoupe exactement celui des sessions de trafic.
    """
    field = cfg.get("es_type_field")
    if not field:
        return []
    return [{"terms": {field: ["traffic", "utm", "forward"]}}]



def filiale_style(name: str) -> tuple[str, str]:
    digest = hashlib.md5(name.strip().lower().encode("utf-8")).hexdigest()
    return name.strip() or "Inconnue", FILIALE_PALETTE[int(digest[:2], 16) % len(FILIALE_PALETTE)]


def _rng(*parts: object) -> random.Random:
    seed = ":".join(str(part) for part in parts)
    return random.Random(hashlib.md5(seed.encode("utf-8")).hexdigest())


def _buckets(start: datetime, end: datetime, interval: str) -> list[datetime]:
    step = INTERVAL_SECONDS[interval]
    current = int(start.timestamp()) - (int(start.timestamp()) % step)
    limit = int(end.timestamp())
    result: list[datetime] = []
    while current <= limit:
        result.append(datetime.fromtimestamp(current, tz=timezone.utc))
        current += step
    return result or [start]


def _daily_factor(moment: datetime) -> float:
    hour = moment.hour + moment.minute / 60
    return 0.45 + 0.55 * math.sin((hour / 24) * 2 * math.pi - math.pi / 2)


def _select(direction: str, bytes_in: float, bytes_out: float) -> float:
    if direction == "in":
        return bytes_in
    if direction == "out":
        return bytes_out
    return bytes_in + bytes_out


def _demo_series(
    start: datetime, end: datetime, interval: str, entries: list[tuple[str, float]]
):
    step = INTERVAL_SECONDS[interval]
    moments = _buckets(start, end, interval)
    labels = [moment.isoformat() for moment in moments]
    points = {name: [] for name, _ in entries}
    totals = {name: 0.0 for name, _ in entries}

    for moment in moments:
        rng = _rng("series", moment.isoformat())
        total_mbps = 420 * _daily_factor(moment) * rng.uniform(0.85, 1.15)
        for name, share in entries:
            value = total_mbps * share * rng.uniform(0.82, 1.18)
            points[name].append(round(value, 3))
            totals[name] += value * step / 8 * 1_000_000  # octets
    return labels, points, totals


# ---------------------------------------------------------------------------
# Séries temporelles (par filiale ou par sortie)
# ---------------------------------------------------------------------------
def _range_filters(cfg: dict, start: datetime, end: datetime) -> list[dict]:
    """Fenêtre temporelle + restriction aux sessions de trafic."""
    return [
        {
            "range": {
                cfg["es_timestamp_field"]: {
                    "gte": start.isoformat(),
                    "lte": end.isoformat(),
                }
            }
        }
    ] + traffic_only_filters(cfg)


def timeseries(
    start: datetime,
    end: datetime,
    interval: str,
    direction: str,
    dimension: str = "filiale",
):
    cfg = runtime_config()
    step = INTERVAL_SECONDS[interval]
    # Une série par /24 ; les noms de filiales sont recomposés dans le service.
    nets = fill_nets() if dimension == "filiale" else {}
    field = cfg["es_link_field"] if dimension == "link" else None

    if dimension == "filiale":
        inner = {
            "segment": {
                "filters": {"filters": nets},
                "aggs": {
                    "in": {"sum": {"field": cfg["es_in_field"]}},
                    "out": {"sum": {"field": cfg["es_out_field"]}},
                },
            }
        }
    else:
        inner = {
            "segment": {
                "terms": {"field": field, "size": 100},
                "aggs": {
                    "in": {"sum": {"field": cfg["es_in_field"]}},
                    "out": {"sum": {"field": cfg["es_out_field"]}},
                },
            }
        }

    body = {
        "size": 0,
        "query": {"bool": {"filter": _range_filters(cfg, start, end)}},
        "aggs": {
            "by_time": {
                "date_histogram": {
                    "field": cfg["es_timestamp_field"],
                    "fixed_interval": interval,
                    "min_doc_count": 0,
                },
                "aggs": inner,
            }
        },
    }

    response = _search(cfg, cfg["es_index_traffic"], body)
    if response is not None:
        try:
            buckets = response["aggregations"]["by_time"]["buckets"]
            labels = [bucket["key_as_string"] for bucket in buckets]
            points: dict[str, list[float | None]] = {}
            totals: dict[str, float] = {}
            for index, bucket in enumerate(buckets):
                node = bucket["segment"]["buckets"]
                terms = (
                    [{"key": name, **item} for name, item in node.items()]
                    if dimension == "filiale"
                    else node
                )
                for term in terms:
                    key = term["key"]
                    raw = _select(direction, term["in"]["value"], term["out"]["value"])
                    mbps = round(raw * 8 / step / 1_000_000, 3)
                    points.setdefault(key, [None] * len(buckets))[index] = mbps
                    totals[key] = totals.get(key, 0.0) + raw
            if points:
                return "elasticsearch", labels, points, totals
        except (KeyError, TypeError, IndexError) as exc:
            logger.warning("Réponse Elasticsearch inattendue (séries) : %s", exc)

    if dimension == "filiale" and nets:
        entries = [(name, 0.12) for name in nets]
        labels, points, totals = _demo_series(start, end, interval, entries)
        return "demo", labels, points, totals

    entries = DEMO_FILIALES if dimension == "filiale" else DEMO_LINK_WEIGHTS
    labels, points, totals = _demo_series(start, end, interval, entries)
    return "demo", labels, points, totals


# ---------------------------------------------------------------------------
# Répartition par filiale
# ---------------------------------------------------------------------------
def filiale_totals(start: datetime, end: datetime, direction: str):
    """Totaux par filiale, à partir des réseaux /24 du référentiel.

    Chaque réseau est attribué à sa filiale majoritaire : c'est exact pour
    l'essentiel du trafic, et assez rapide pour un rafraîchissement continu
    (4,9 s sur 7 jours contre 19,5 s en descendant à l'IP).
    """
    cfg = runtime_config()
    response = _filiale_totals_by_net(cfg, start, end)
    if response is not None:
        try:
            buckets = response["aggregations"]["nets"]["buckets"]
            ref = referentiel()
            merged: dict[str, list[float]] = {}
            # Toutes les filiales du référentiel sortent, même à zéro.
            for name in ref.names:
                merged[name] = [0.0, 0.0]
            for net, item in buckets.items():
                name = ref.nets.get(net)
                if not name:
                    continue
                slot = merged.setdefault(name, [0.0, 0.0])
                slot[0] += item["in"]["value"]
                slot[1] += item["out"]["value"]

            if merged:
                rows = [(name, values[0], values[1]) for name, values in merged.items()]
                return "elasticsearch", rows
        except (KeyError, TypeError) as exc:
            logger.warning("Réponse Elasticsearch inattendue (filiales) : %s", exc)

    span_hours = max((end - start).total_seconds() / 3600, 1)
    names = [name for name in referentiel().names if name]

    rows = []
    for name in names:
        rng = _rng("filiale", name)
        total_bytes = 190 * 0.05 * rng.uniform(0.85, 1.15) * 3600 * span_hours * 1e6 / 8
        rows.append((name, total_bytes * 0.58, total_bytes * 0.42))
    return "demo", rows


# ---------------------------------------------------------------------------
# Top URL / devices
# ---------------------------------------------------------------------------
def top_urls(start: datetime, end: datetime, direction: str, limit: int):
    cfg = runtime_config()
    body = {
        "size": 0,
        "query": {
            "bool": {
                "filter": [
                    {
                        "range": {
                            cfg["es_timestamp_field"]: {
                                "gte": start.isoformat(),
                                "lte": end.isoformat(),
                            }
                        }
                    }
                ]
            }
        },
        "aggs": {
            "by_url": {
                "terms": {"field": cfg["es_url_field"], "size": limit},
                "aggs": {
                    "in": {"sum": {"field": cfg["es_in_field"]}},
                    "out": {"sum": {"field": cfg["es_out_field"]}},
                },
            }
        },
    }
    response = _search(cfg, cfg["es_index_urls"], body)
    if response is not None:
        try:
            rows = []
            for term in response["aggregations"]["by_url"]["buckets"]:
                raw = _select(direction, term["in"]["value"], term["out"]["value"])
                rows.append((term["key"], term["doc_count"], raw))
            if rows:
                return "elasticsearch", rows[:limit]
        except (KeyError, TypeError) as exc:
            logger.warning("Réponse Elasticsearch inattendue (urls) : %s", exc)

    span_hours = max((end - start).total_seconds() / 3600, 1)
    rows = []
    for url, share in DEMO_URLS:
        rng = _rng("url", url)
        hits = int(span_hours * share * rng.uniform(400, 900))
        total_mbps = 190 * share * rng.uniform(0.8, 1.2)
        rows.append((url, hits, total_mbps * span_hours * 0.45 * 1e9))
    return "demo", rows[:limit]


def discover_segments(days: int = 2) -> dict:
    """Valeurs réellement présentes dans Elasticsearch pour configurer les filiales.

    Renvoie les pare-feux, les interfaces internes (avec leur volume) et les
    principaux sous-réseaux /24 vus comme sources internes.
    """
    cfg = runtime_config()
    window = f"now-{max(int(days), 1)}d"
    body = {
        "size": 0,
        "query": {"bool": {"filter": [{"range": {cfg["es_timestamp_field"]: {"gte": window}}}]}},
        "aggs": {
            "firewalls": {
                "terms": {"field": cfg["es_filiale_field"], "size": 50},
                "aggs": {
                    "in": {"sum": {"field": cfg["es_in_field"]}},
                    "out": {"sum": {"field": cfg["es_out_field"]}},
                },
            },
            "interfaces": {
                "terms": {"field": cfg["es_src_interface_field"], "size": 60},
                "aggs": {
                    "in": {"sum": {"field": cfg["es_in_field"]}},
                    "out": {"sum": {"field": cfg["es_out_field"]}},
                },
            },
            "subnets": {
                "terms": {"field": cfg["es_ip_field"], "size": 4000},
                "aggs": {"in": {"sum": {"field": cfg["es_in_field"]}}},
            },
        },
    }
    response = _search(cfg, cfg["es_index_traffic"], body)
    if response is None:
        return {"source": "unavailable", "firewalls": [], "interfaces": [], "subnets": []}

    aggregations = response.get("aggregations", {})
    firewalls = [
        {
            "value": bucket["key"],
            "gb": round((bucket["in"]["value"] + bucket["out"]["value"]) / 1e9, 1),
        }
        for bucket in aggregations.get("firewalls", {}).get("buckets", [])
    ]
    interfaces = [
        {
            "value": bucket["key"],
            "gb": round((bucket["in"]["value"] + bucket["out"]["value"]) / 1e9, 1),
        }
        for bucket in aggregations.get("interfaces", {}).get("buckets", [])
    ]

    subnets: dict[str, float] = {}
    for bucket in aggregations.get("subnets", {}).get("buckets", []):
        octets = str(bucket["key"]).split(".")
        if len(octets) != 4:
            continue
        prefix = ".".join(octets[:3]) + ".0/24"
        subnets[prefix] = subnets.get(prefix, 0.0) + bucket["in"]["value"]
    top_subnets = sorted(subnets.items(), key=lambda item: item[1], reverse=True)[:60]

    return {
        "source": "elasticsearch",
        "firewalls": firewalls,
        "interfaces": interfaces,
        "subnets": [{"value": key, "gb": round(value / 1e9, 1)} for key, value in top_subnets],
    }


def _name_from_buckets(buckets: list[dict], ip: str) -> str | None:
    """Premier libellé réellement parlant : ni l'IP elle-même, ni un UUID.

    Le FortiGate recopie l'IP dans `srcname` quand il n'a pas résolu le poste.
    Ces valeurs sont écartées pour ne garder que les vrais noms de machine.
    """
    for bucket in buckets:
        key = (bucket.get("key") or "").strip()
        if not key or key == ip:
            continue
        if IPV4_RE.match(key) or UUID_RE.match(key):
            continue
        return key
    return None


def top_devices(
    start: datetime,
    end: datetime,
    direction: str,
    limit: int,
    filiales: list[str] | None = None,
    segment: str | None = None,
    interfaces: list[str] | None = None,
    search: str | None = None,
):
    cfg = runtime_config()
    filters: list[dict] = _range_filters(cfg, start, end)

    parts = segment_filters(cfg)
    if segment and segment in ref_names(cfg):
        # Filiale du référentiel : ce sont ses réseaux qui délimitent le top.
        nets = referentiel().networks_of(segment)
        filters.append({"bool": {"should": [{"term": {cfg["es_ip_field"]: n}} for n in nets], "minimum_should_match": 1}})
    elif interfaces:
        # Une ou plusieurs interfaces d'entrée.
        filters.append({"terms": {cfg["es_src_interface_field"]: interfaces}})
    elif segment:
        filters.append({"term": {cfg["es_src_interface_field"]: segment}})
    elif filiales:
        filters.append({"terms": {cfg["es_filiale_field"]: filiales}})

    # Les scans Internet (deny, ports WAN) polluent le classement : on ne garde
    # que les sources internes pour un filtre par interface.
    if cfg.get("es_segment_internal_only") and (interfaces or (segment and segment not in ref_names(cfg))):
        filters.append(
            {
                "bool": {
                    "should": [{"term": {cfg["es_ip_field"]: net}} for net in INTERNAL_NETS],
                    "minimum_should_match": 1,
                }
            }
        )

    # Une recherche libre filtre les documents avant le classement : IP
    # exacte, préfixe d'IP (x.y.z) ou fragment de nom d'appareil.
    term = (search or "").strip()
    if term:
        # « 172.25.57. » comme « 172.25.57 » désignent le même sous-réseau.
        ip_term = term.rstrip(".")
        if IPV4_RE.match(ip_term):
            filters.append({"term": {cfg["es_ip_field"]: ip_term}})
        elif IP_PREFIX_RE.match(ip_term):
            # `source.ip` est un champ de type `ip` : pas de wildcard possible,
            # on borne la plage d'adresses correspondant au préfixe.
            octets = ip_term.split(".")
            low = ".".join(octets + ["0"] * (4 - len(octets)))
            high = ".".join(octets + ["255"] * (4 - len(octets)))
            filters.append(
                {
                    "range": {
                        cfg["es_ip_field"]: {
                            "gte": low,
                            "lte": high,
                        }
                    }
                }
            )
        else:
            filters.append(
                {
                    "bool": {
                        "should": [
                            {
                                "wildcard": {
                                    cfg["es_hostname_field"]: {
                                        "value": f"*{term}*",
                                        "case_insensitive": True,
                                    }
                                }
                            },
                            # `srcname` est analysé en minuscules : une recherche
                            # par sous-chaîne devient un match sur ses termes.
                            {
                                "match": {
                                    cfg["es_hostname_field"]: {
                                        "query": term,
                                        "operator": "and",
                                    }
                                }
                            },
                        ],
                        "minimum_should_match": 1,
                    }
                }
            )

    # Le nom d'hôte est résolu dans chaque bucket du top : un champ calculé
    # sur tous les documents coûterait 6 fois plus cher.
    body: dict = {
        "size": 0,
        "query": {"bool": {"filter": filters}},
        "aggs": {
            "by_device": {
                "terms": {
                    "field": cfg["es_device_field"],
                    "size": max(limit * 3, limit),
                },
                "aggs": {
                    "in": {"sum": {"field": cfg["es_in_field"]}},
                    "out": {"sum": {"field": cfg["es_out_field"]}},
                    "host": {"terms": {"field": cfg["es_hostname_field"], "size": 8}},
                },
            }
        },
    }

    response = _search(cfg, cfg["es_index_devices"], body)
    if response is not None:
        try:
            rows = []
            for term_bucket in response["aggregations"]["by_device"]["buckets"]:
                ip = term_bucket["key"]
                raw = _select(direction, term_bucket["in"]["value"], term_bucket["out"]["value"])
                hosts = term_bucket.get("host", {}).get("buckets") or []
                name = _name_from_buckets(hosts, ip)
                if name:
                    rows.append((name, term_bucket["doc_count"], raw, ip))
                else:
                    rows.append((ip, term_bucket["doc_count"], raw, None))
            # Un même poste peut apparaître sous plusieurs IP : on garde, par
            # nom, l'adresse qui a réellement porté le plus de trafic.
            if any(row[3] for row in rows):
                merged: dict[str, tuple] = {}
                for name, hits, raw, ip in rows:
                    if ip is None:
                        merged.setdefault(name, (name, hits, raw, None))
                        continue
                    current = merged.get(name)
                    if current is None:
                        merged[name] = (name, hits, raw, ip)
                    else:
                        merged[name] = (
                            name,
                            current[1] + hits,
                            current[2] + raw,
                            current[3] if current[2] >= raw else ip,
                        )
                rows = list(merged.values())
            rows.sort(key=lambda item: item[2], reverse=True)
            # Elasticsearch a répondu : une liste vide est un résultat valide
            # (recherche sans correspondance), pas une panne.
            return "elasticsearch", rows[:limit]
        except (KeyError, TypeError) as exc:
            logger.warning("Réponse Elasticsearch inattendue (devices) : %s", exc)

    span_hours = max((end - start).total_seconds() / 3600, 1)
    rows = []
    for name, share in DEMO_DEVICES:
        rng = _rng("device", name)
        total_mbps = 190 * share * rng.uniform(0.75, 1.25)
        rows.append(
            (
                name,
                int(span_hours * share * rng.uniform(20, 80)),
                total_mbps * span_hours * 0.45 * 1e9,
                None,
            )
        )
    rows.sort(key=lambda item: item[2], reverse=True)
    return "demo", rows[:limit]
