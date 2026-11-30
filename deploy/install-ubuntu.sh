#!/usr/bin/env bash
# Installation complète de DSI_INFRA sur Ubuntu 22.04 / 24.04.
#
#   sudo bash deploy/install-ubuntu.sh dsi.exemple.mg
#
# Le script installe les dépendances système, crée l'utilisateur applicatif,
# l'environnement Python, applique les migrations et prépare le build frontend.
# Il est idempotent : on peut le relancer après une mise à jour du dépôt.
set -euo pipefail

DOMAIN="${1:-dsi-infra.local}"
APP_DIR="/opt/dsi-infra"
WEB_DIR="/var/www/dsi-infra"
APP_USER="dsi"
DB_NAME="dsi_infra"
DB_USER="dsi_app"

if [[ $EUID -ne 0 ]]; then
    echo "Ce script doit être lancé avec sudo." >&2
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
if ! command -v node >/dev/null || [[ "$(node -v | cut -c2-3)" -lt 18 ]]; then
    curl -fsSL https://deb.nodesource.com/setup_20.x | bash -
    apt-get install -y nodejs
fi

echo "== 2. Utilisateur applicatif =="
id -u "$APP_USER" >/dev/null 2>&1 || useradd --system --create-home --shell /usr/sbin/nologin "$APP_USER"
mkdir -p "$WEB_DIR"
chown -R "$APP_USER":www-data "$WEB_DIR"

echo "== 3. Base PostgreSQL =="
sudo -u postgres psql -tc "SELECT 1 FROM pg_roles WHERE rolname='${DB_USER}'" | grep -q 1 \
    || sudo -u postgres psql -c "CREATE ROLE ${DB_USER} LOGIN PASSWORD 'CHANGER_MOI';"
sudo -u postgres psql -tc "SELECT 1 FROM pg_database WHERE datname='${DB_NAME}'" | grep -q 1 \
    || sudo -u postgres createdb -O "${DB_USER}" "${DB_NAME}"

echo "== 4. Environnement Python =="
cd "$APP_DIR/code/backend"
[[ -d .venv ]] || sudo -u "$APP_USER" python3 -m venv .venv
sudo -u "$APP_USER" .venv/bin/pip install --upgrade pip
sudo -u "$APP_USER" .venv/bin/pip install -r requirements.txt

if [[ ! -f .env ]]; then
    echo "!! .env absent : copie du modèle. Édite-le puis relance le script." >&2
    cp .env.example .env
    chown "$APP_USER":www-data .env
    chmod 640 .env
fi

echo "== 5. Migrations et référentiel =="
sudo -u "$APP_USER" .venv/bin/alembic upgrade head
sudo -u "$APP_USER" .venv/bin/python -m scripts.import_referentiel || true

echo "== 6. Build du frontend =="
cd "$APP_DIR/code/frontend"
sudo -u "$APP_USER" npm ci
sudo -u "$APP_USER" npm run build
rsync -a --delete dist/ "$WEB_DIR/"
chown -R root:www-data "$WEB_DIR"

echo "== 7. Services =="
sed "s/dsi-infra.local/${DOMAIN}/" "$APP_DIR/deploy/nginx-dsi-infra.conf" \
    > /etc/nginx/sites-available/dsi-infra
ln -sf /etc/nginx/sites-available/dsi-infra /etc/nginx/sites-enabled/dsi-infra
rm -f /etc/nginx/sites-enabled/default
nginx -t
systemctl reload nginx

cp "$APP_DIR/deploy/dsi-infra-api.service" /etc/systemd/system/dsi-infra-api.service
systemctl daemon-reload
systemctl enable --now dsi-infra-api
systemctl restart dsi-infra-api

echo
echo "Installation terminée."
echo "  API    : systemctl status dsi-infra-api"
echo "  Nginx  : curl -I http://${DOMAIN}/"
echo "  Logs   : journalctl -u dsi-infra-api -f"
