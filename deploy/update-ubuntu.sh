# Mise à jour d'un déploiement existant (après git pull).
#
#   sudo bash deploy/update-ubuntu.sh
set -euo pipefail

APP_DIR="/opt/dsi-infra"
WEB_DIR="/var/www/dsi-infra"

cd "$APP_DIR"
# Le CSV de référentiel reste à la racine : jamais écrasé par une mise à jour.
git pull --ff-only

cd "$APP_DIR/code/backend"
sudo -u dsi .venv/bin/pip install -r requirements.txt
sudo -u dsi .venv/bin/alembic upgrade head
# Le référentiel (filiales/réseaux) est rechargé au démarrage de l'API.

cd "$APP_DIR/code/frontend"
sudo -u dsi npm ci
sudo -u dsi npm run build
rsync -a --delete dist/ "$WEB_DIR/"
chown -R root:www-data "$WEB_DIR"

systemctl restart dsi-infra-api
systemctl reload nginx
echo "Mise à jour terminée."
