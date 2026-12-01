#!/usr/bin/env bash
# Installation complète de DSI_INFRA sur Ubuntu 22.04 / 24.04.
#
#   cd /opt/dsi-infra
#   sudo bash deploy/install-ubuntu.sh            # accès par adresse IP
#   sudo bash deploy/install-ubuntu.sh dsi.exemple.mg   # accès par nom de domaine
#
# Le script est idempotent : on peut le relancer après une correction.
set -euo pipefail

DOMAIN="${1:-_}"
# Le port 80 peut déjà être pris (autre site sur le serveur). 8080 par défaut.
#   2e argument : port HTTP du site
#   3e argument : adresse d'écoute (vide = toutes les interfaces)
#   4e argument : port interne de l'API (8100 par défaut, distinct des autres
#                 applications du serveur qui utilisent souvent 8000)
#   sudo bash install-ubuntu.sh <domaine_ou_->_ <port> <ip_ou_rien> <port_api>
HTTP_PORT="${2:-8080}"
BIND_ADDR="${3:-}"
API_PORT="${4:-8100}"
APP_DIR="/opt/dsi-infra"
WEB_DIR="/var/www/dsi-infra"
APP_USER="dsi"
DB_NAME="dsi_infra"
DB_USER="dsi_app"

if [[ $EUID -ne 0 ]]; then
    echo "Ce script doit être lancé avec sudo." >&2
    exit 1
fi

if [[ ! -d "$APP_DIR/code/backend" ]]; then
    echo "Dépôt introuvable dans $APP_DIR. Clone d'abord le projet :" >&2
    echo "  sudo git clone <URL_DU_DEPOT> $APP_DIR" >&2
    exit 1
fi

echo "== 1. Paquets système =="
apt-get update
apt-get install -y \
    python3 python3-venv python3-dev build-essential \
    postgresql postgresql-contrib \
    nginx \
    curl git rsync

# Node 20 (dépôt officiel NodeSource) — Ubuntu fournit une version trop ancienne.
NODE_MAJOR="$(node -v 2>/dev/null | sed 's/^v//' | cut -d. -f1 || echo 0)"
if [[ "${NODE_MAJOR:-0}" -lt 18 ]]; then
    curl -fsSL https://deb.nodesource.com/setup_20.x | bash -
    apt-get install -y nodejs
fi

echo "== 2. Utilisateur applicatif =="
id -u "$APP_USER" >/dev/null 2>&1 \
    || useradd --system --create-home --shell /usr/sbin/nologin "$APP_USER"
# Sans ce chown, `sudo -u dsi pip install` échoue : le dépôt appartient à root.
chown -R "$APP_USER":www-data "$APP_DIR"

mkdir -p "$WEB_DIR"
chown -R "$APP_USER":www-data "$WEB_DIR"

echo "== 3. Base PostgreSQL =="
systemctl enable --now postgresql

DB_PASSWORD=""
if ! sudo -u postgres psql -tc "SELECT 1 FROM pg_roles WHERE rolname='${DB_USER}'" | grep -q 1; then
    # Mot de passe aléatoire : affiché une seule fois, à reporter dans .env.
    DB_PASSWORD="$(python3 -c 'import secrets; print(secrets.token_urlsafe(24))')"
    sudo -u postgres psql -c "CREATE ROLE ${DB_USER} LOGIN PASSWORD '${DB_PASSWORD}';"
    echo "Mot de passe PostgreSQL créé pour ${DB_USER} :"
    echo "   ${DB_PASSWORD}"
    echo "   Reporte-le dans DATABASE_URL du .env"
fi
sudo -u postgres psql -tc "SELECT 1 FROM pg_database WHERE datname='${DB_NAME}'" | grep -q 1 \
    || sudo -u postgres createdb -O "${DB_USER}" "${DB_NAME}"

echo "== 4. Environnement Python =="
cd "$APP_DIR/code/backend"
# Un clone fait avec sudo appartient à root : on remet les droits juste avant,
# sinon `sudo -u dsi python -m venv` échoue (Permission denied sur .venv).
chown -R "$APP_USER":www-data "$APP_DIR"

# Un .venv créé par une tentative précédente en root est inutilisable : on le
# recrée plutôt que de faire échouer l'installation.
if [[ -d .venv ]] && [[ ! -x .venv/bin/python ]]; then
    echo "(.venv incomplet détecté : recréation)"
    rm -rf .venv
fi
[[ -d .venv ]] || sudo -u "$APP_USER" python3 -m venv .venv
sudo -u "$APP_USER" .venv/bin/pip install --upgrade pip
sudo -u "$APP_USER" .venv/bin/pip install -r requirements.txt

if [[ ! -f .env ]]; then
    cp .env.example .env
    chown "$APP_USER":www-data .env
    chmod 640 .env

    # Si le rôle existait déjà (installation précédente interrompue), son mot
    # de passe est inconnu : on le réinitialise pour que DATABASE_URL soit
    # forcément juste. L'application est le seul client de ce rôle.
    if [[ -z "$DB_PASSWORD" ]]; then
        DB_PASSWORD="$(python3 -c 'import secrets; print(secrets.token_urlsafe(24))')"
        sudo -u postgres psql -c "ALTER ROLE ${DB_USER} PASSWORD '${DB_PASSWORD}';" >/dev/null
        echo "Mot de passe PostgreSQL réinitialisé pour ${DB_USER} :"
        echo "   ${DB_PASSWORD}"
    fi

    sed -i "s|^DATABASE_URL=.*|DATABASE_URL=postgresql+psycopg://${DB_USER}:${DB_PASSWORD}@localhost:5432/${DB_NAME}|" .env
    sed -i "s|^JWT_SECRET=.*|JWT_SECRET=$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')|" .env

    # L'origine publique conditionne le CORS et le cookie de session : on la
    # pré-remplit avec l'adresse du serveur pour éviter un échec silencieux.
    if [[ "$DOMAIN" != "_" ]]; then
        sed -i "s|^FRONTEND_ORIGIN=.*|FRONTEND_ORIGIN=http://${DOMAIN}|" .env
    else
        SERVER_IP="$(hostname -I 2>/dev/null | awk '{print $1}')"
        if [[ -n "$SERVER_IP" ]]; then
            sed -i "s|^FRONTEND_ORIGIN=.*|FRONTEND_ORIGIN=http://${SERVER_IP}|" .env
        fi
    fi

    echo
    echo "############################################################"
    echo "# .env créé. DATABASE_URL, JWT_SECRET et FRONTEND_ORIGIN"
    echo "# sont déjà remplis automatiquement."
    echo "#"
    echo "# Il ne reste QUE ces deux valeurs à saisir :"
    echo "#   ES_API_KEY=<ta clé Elasticsearch>"
    echo "#   ES_URL=<https://IP_DU_CLUSTER:9200>"
    echo "#"
    echo "#   sudo nano $APP_DIR/code/backend/.env"
    echo "#"
    echo "# Puis relancer cette même commande."
    echo "############################################################"
    exit 0
fi

echo "== 5. Migrations et référentiel =="
# Garde-fou : si alembic_version annonce des migrations mais que les tables
# n'existent pas (transaction annulée par un échec précédent), on repart d'un
# marqueur vierge pour que `upgrade head` recrée réellement le schéma.
HAS_FILIALES="$(sudo -u "$APP_USER" .venv/bin/python -c "
from sqlalchemy import text
from app.db.session import engine
with engine.connect() as c:
    print(c.execute(text(\"SELECT to_regclass('public.filiales') IS NOT NULL\")).scalar())
" 2>/dev/null || echo False)"

if [[ "$HAS_FILIALES" == "False" ]]; then
    HAS_MARKER="$(sudo -u "$APP_USER" .venv/bin/python -c "
from sqlalchemy import text
from app.db.session import engine
with engine.connect() as c:
    print(c.execute(text(\"SELECT to_regclass('public.alembic_version') IS NOT NULL\")).scalar())
" 2>/dev/null || echo False)"
    if [[ "$HAS_MARKER" == "True" ]]; then
        echo "(marqueur Alembic incohérent : réinitialisation du suivi des migrations)"
        sudo -u "$APP_USER" .venv/bin/python -c "
from sqlalchemy import text
from app.db.session import engine
with engine.begin() as c:
    c.execute(text('DROP TABLE alembic_version'))
"
    fi
fi

sudo -u "$APP_USER" .venv/bin/alembic upgrade head
sudo -u "$APP_USER" .venv/bin/python -m scripts.import_referentiel || \
    echo "(référentiel non importé : vérifie FILIALES_CSV_PATH et le CSV)"

echo "== 6. Build du frontend =="
cd "$APP_DIR/code/frontend"
sudo -u "$APP_USER" npm ci
sudo -u "$APP_USER" npm run build
rsync -a --delete dist/ "$WEB_DIR/"
chown -R root:www-data "$WEB_DIR"

echo "== 7. API (systemd, port ${API_PORT}) =="
# Le port est écrit dans le .env : l'unité systemd le lit via ${API_PORT}.
cd "$APP_DIR/code/backend"
if grep -q '^API_PORT=' .env; then
    sudo -u "$APP_USER" sed -i "s|^API_PORT=.*|API_PORT=${API_PORT}|" .env
else
    printf '\n# Port interne de l API ecoute par uvicorn (Nginx relaie vers celui-ci).\nAPI_PORT=%s\n' \
        "${API_PORT}" | sudo -u "$APP_USER" tee -a .env >/dev/null
fi

cp "$APP_DIR/deploy/dsi-infra-api.service" /etc/systemd/system/dsi-infra-api.service
systemctl daemon-reload
systemctl enable dsi-infra-api
systemctl restart dsi-infra-api

# Vérifie que l'API répond vraiment avant de toucher à Nginx.
sleep 3
if curl -fsS "http://127.0.0.1:${API_PORT}/health" >/dev/null 2>&1; then
    echo "(API joignable sur 127.0.0.1:${API_PORT})"
else
    echo "!! L'API ne répond pas sur 127.0.0.1:${API_PORT}."
    echo "   Voir : journalctl -u dsi-infra-api -n 40 --no-pager"
fi

echo "== 8. Nginx (port ${HTTP_PORT}${BIND_ADDR:+, adresse ${BIND_ADDR}}) =="
# Avec adresse : "172.27.28.60:8080". Sans : "8080" (toutes les interfaces).
if [[ -n "$BIND_ADDR" ]]; then
    LISTEN_VALUE="${BIND_ADDR}:${HTTP_PORT}"
else
    LISTEN_VALUE="${HTTP_PORT}"
fi
sed -e "s/dsi-infra.local/${DOMAIN}/" \
    -e "s/LISTEN_PLACEHOLDER/${LISTEN_VALUE}/" \
    -e "s/API_PORT/${API_PORT}/g" \
    "$APP_DIR/deploy/nginx-dsi-infra.conf" > /etc/nginx/sites-available/dsi-infra
ln -sf /etc/nginx/sites-available/dsi-infra /etc/nginx/sites-enabled/dsi-infra
# Ne pas supprimer le site par défaut : sur ce serveur, le port 80 peut être
# utilisé par une autre application. On vérifie seulement les conflits.
nginx -t
systemctl enable nginx
systemctl reload nginx

IP="${BIND_ADDR:-$(hostname -I | awk '{print $1}')}"
echo
echo "Installation terminée."
echo
echo "  Application : http://${IP}:${HTTP_PORT}/"
echo "  API santé   : curl http://127.0.0.1:8000/health"
echo "  Statut API  : systemctl status dsi-infra-api"
echo "  Logs API    : journalctl -u dsi-infra-api -f"
echo
echo "Rappel : FRONTEND_ORIGIN du .env doit valoir http://${IP}:${HTTP_PORT}"
echo
echo "Comptes à créer : sudo -u ${APP_USER} $APP_DIR/code/backend/.venv/bin/python -m scripts.seed"
