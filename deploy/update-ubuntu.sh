#!/usr/bin/env bash
# Mise à jour d'un déploiement existant.
#
#   sudo bash /opt/dsi-infra/deploy/update-ubuntu.sh
#
# Le .env et le fichier CSV ne sont jamais écrasés : le .env est ignoré par
# Git, et le CSV n'est modifié que s'il change réellement en amont.
set -euo pipefail

APP_DIR="/opt/dsi-infra"
WEB_DIR="/var/www/dsi-infra"
APP_USER="dsi"

cd "$APP_DIR"

# 1. Ignorer les différences de permissions.
#    Sans cela, un simple `chmod +x` (fait par ce dépôt lui-même) rend Git
#    persuadé que le fichier a été modifié localement, et le pull échoue avec
#    « Your local changes ... would be overwritten by merge ».
sudo -u "$APP_USER" git config core.fileMode false

# 2. Autostash : si une vraie modification locale subsiste (édition manuelle
#    d'un fichier versionné), elle est mise de côté le temps du pull puis
#    restaurée, au lieu de bloquer la mise à jour.
sudo -u "$APP_USER" git pull --ff-only --autostash

# 3. Dépendances et schéma.
cd "$APP_DIR/code/backend"
sudo -u "$APP_USER" .venv/bin/pip install -r requirements.txt
sudo -u "$APP_USER" .venv/bin/alembic upgrade head

# 4. Frontend : build statique servi par Nginx.
cd "$APP_DIR/code/frontend"
sudo -u "$APP_USER" npm ci
sudo -u "$APP_USER" npm run build
rsync -a --delete dist/ "$WEB_DIR/"
chown -R root:www-data "$WEB_DIR"

# 5. Redémarrage (le référentiel filiales est relu au démarrage de l'API).
systemctl restart dsi-infra-api
systemctl reload nginx
echo "Mise à jour terminée."
