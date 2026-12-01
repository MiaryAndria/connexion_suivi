from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuration de l'application, chargée depuis le fichier .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: str = "development"
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/dsi_infra"
    frontend_origin: str = "http://localhost:5173"

    jwt_secret: str = "dev-only-secret-change-me"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 15
    refresh_token_days: int = 7
    login_rate_limit: str = "10/minute"

    # ---- Elasticsearch : source unique des données de trafic ----------------
    # Aucun historique n'est stocké en PostgreSQL (uniquement les comptes).
    es_url: str = "http://172.27.28.20:9200"
    es_api_key: str = ""
    es_index_traffic: str = "fai-traffic-*"
    es_index_urls: str = "fai-urls-*"
    es_index_devices: str = "fai-devices-*"
    es_timestamp_field: str = "@timestamp"
    es_link_field: str = "link.keyword"
    es_filiale_field: str = "filiale.keyword"
    es_in_field: str = "bytes_in"
    es_out_field: str = "bytes_out"
    es_url_field: str = "url.keyword"
    es_device_field: str = "device.keyword"
    # Champs utilisés par le découpage en filiales (segments) : IP source,
    # nom d'hôte résolu par le pare-feu et interface d'entrée.
    es_ip_field: str = "source.ip"
    es_hostname_field: str = "fortinet.firewall.srcname"
    es_src_interface_field: str = "observer.ingress.interface.name"
    es_type_field: str = "fortinet.firewall.type"
    es_segment_internal_only: bool = True
    # Référentiel des réseaux par filiale (fichier CSV fourni par l'exploitation).
    filiales_csv_path: str = ""
    es_timeout_seconds: float = 6.0
    es_verify_ssl: bool = True
    # Données réelles par défaut : le repli de démonstration se règle
    # depuis le backoffice (ou via ES_DEMO_FALLBACK).
    es_demo_fallback: bool = False
    refresh_interval_seconds: int = 30

    # Le cookie de rafraîchissement n'est envoyé par le navigateur qu'en HTTPS
    # quand `secure` est actif. Dissocié de `env` : un déploiement en production
    # accessible en HTTP sur le réseau interne (avant d'avoir un domaine) doit
    # pouvoir fonctionner. Forcer à true dès que le site passe en HTTPS.
    cookie_secure: bool | None = None

    @property
    def is_production(self) -> bool:
        return self.env.lower() == "production"

    @property
    def refresh_cookie_secure(self) -> bool:
        """`Secure` sur le cookie de session.

        Par défaut : actif en production. `COOKIE_SECURE` permet de forcer
        true/false, notamment pour un accès HTTP sur réseau interne.
        """
        if self.cookie_secure is not None:
            return self.cookie_secure
        return self.is_production

    @field_validator("jwt_secret")
    @classmethod
    def _reject_short_secret(cls, value: str) -> str:
        if len(value) < 16:
            raise ValueError("JWT_SECRET doit contenir au moins 16 caractères.")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
