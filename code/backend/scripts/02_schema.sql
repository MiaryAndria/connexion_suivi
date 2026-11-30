-- =============================================================================
-- FAI Monitoring — schéma des comptes (PostgreSQL 16)
--
-- Les métriques NE SONT PAS stockées ici : elles sont lues dans Elasticsearch.
-- Cette base ne contient que les comptes et les sessions de rafraîchissement.
--
--   A. Recommandé : alembic upgrade head
--   B. Manuel     : psql -U postgres -d dsi_infra -f scripts/02_schema.sql
-- =============================================================================

CREATE TYPE user_role AS ENUM ('admin', 'lecteur');

CREATE TABLE users (
    id              SERIAL PRIMARY KEY,
    email           VARCHAR(180) NOT NULL UNIQUE,
    full_name       VARCHAR(120) NOT NULL,
    hashed_password VARCHAR(255) NOT NULL,
    role            user_role    NOT NULL DEFAULT 'lecteur',
    is_active       BOOLEAN      NOT NULL DEFAULT TRUE,
    last_login_at   TIMESTAMPTZ,
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE TABLE refresh_tokens (
    id         SERIAL PRIMARY KEY,
    user_id    INTEGER      NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    token_hash VARCHAR(64)  NOT NULL UNIQUE,
    expires_at TIMESTAMPTZ  NOT NULL,
    revoked_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ  NOT NULL DEFAULT now()
);
CREATE INDEX ix_refresh_tokens_user_id ON refresh_tokens (user_id);

-- Paramètres modifiables depuis le backoffice (surchargent le .env)
CREATE TABLE app_settings (
    key        VARCHAR(60) PRIMARY KEY,
    value      VARCHAR(500) NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------------------
-- Référentiel réseau : filiale <-> réseau, sorties et opérateurs.
-- Les IP des équipements ne sont pas stockées : elles sont lues dans
-- Elasticsearch, filtrées par les réseaux de la filiale.
-- ---------------------------------------------------------------------------
CREATE TABLE filiales (
    id  SERIAL PRIMARY KEY,
    nom VARCHAR(500) NOT NULL UNIQUE
);
CREATE INDEX ix_filiales_nom ON filiales (nom);

CREATE TABLE reseaux (
    id     SERIAL PRIMARY KEY,
    valeur VARCHAR(45) NOT NULL UNIQUE   -- 172.25.72.0/24
);
CREATE INDEX ix_reseaux_valeur ON reseaux (valeur);

CREATE TABLE reseau_filiale (
    id         SERIAL PRIMARY KEY,
    id_reseau  INT NOT NULL REFERENCES reseaux(id)  ON DELETE CASCADE,
    id_filiale INT NOT NULL REFERENCES filiales(id) ON DELETE CASCADE,
    CONSTRAINT uq_reseau_filiale UNIQUE (id_reseau, id_filiale)
);
CREATE INDEX ix_reseau_filiale_id_reseau  ON reseau_filiale (id_reseau);
CREATE INDEX ix_reseau_filiale_id_filiale ON reseau_filiale (id_filiale);

