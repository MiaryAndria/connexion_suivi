#!/usr/bin/env bash
# Mise à jour d'un déploiement existant (après modification du dépôt).
#
#   sudo bash /opt/dsi-infra/deploy/update-ubuntu.sh
set -euo pipefail

APP_DIR="/opt/dsi-infra"
WEB_DIR="/var/www/dsi-infra"
APP_USER="dsi"

cd "$APP_DIR"
# Le .env et le CSV de référentiel ne sont jamais écrasés par un pull.
sudo -u "$APP_USER" git pull --ff-only

cd "$APP_DIR/code/backend"
sudo -u "$APP_USER" .venv/bin/pip install -r requirements.txt
sudo -u "$APP_USER" .venv/bin/alembic upgrade head
# Le référentiel (filiales/réseaux) est relu au démarrage de l'API.

cd "$APP_DIR/code/frontend"
sudo -u "$APP_USER" npm ci
sudo -u "$APP_USER" npm run build
rsync -a --delete dist/ "$WEB_DIR/"
chown -R root:www-data "$WEB_DIR"

systemctl restart dsi-infra-api
systemctl reload nginx
echo "Mise à jour terminée."
