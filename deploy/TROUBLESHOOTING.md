# Dépannage Git sur le serveur
#
# Ce fichier documente les deux erreurs rencontrées au déploiement et leur
# correction. Il n'est pas exécuté automatiquement.

## 1. « fatal: detected dubious ownership in repository »

Cause : le dépôt appartient à `dsi`, mais la commande tourne en `root`.

Solution : toujours piloter Git avec l'utilisateur applicatif.

```bash
cd /opt/dsi-infra
sudo -u dsi git pull --ff-only
sudo -u dsi git status
```

Contournement (déconseillé) : `sudo git config --global --add safe.directory /opt/dsi-infra`.

## 2. « Your local changes to the following files would be overwritten by merge »

Cause : Git compare les permissions Unix des fichiers. Le dépôt exécutait
`chmod +x deploy/*.sh`, ce qui passait un fichier de `644` à `755`. Git voyait
donc une modification locale qui n'en était pas une.

Correctifs appliqués au dépôt :

- les scripts sont enregistrés en mode `100755` dans Git (`git update-index --chmod=+x`) ;
- le `chmod +x` a été retiré du script d'installation ;
- le script de mise à jour pose `core.fileMode false` avant de tirer.

Si l'erreur réapparaît, une seule commande la supprime définitivement :

```bash
cd /opt/dsi-infra
sudo -u dsi git config core.fileMode false
```

Puis :

```bash
sudo -u dsi git pull --ff-only
```

## 3. Rattraper un dépôt déjà bloqué

Pour ignorer les seules modifications de permissions, sans toucher au contenu :

```bash
cd /opt/dsi-infra
sudo -u dsi git config core.fileMode false
sudo -u dsi git status          # doit être propre
sudo -u dsi git pull --ff-only
```

Si des fichiers versionnés ont réellement été modifiés sur le serveur :

```bash
# voir ce qui diffère réellement
sudo -u dsi git diff

# jeter ces modifications locales (le .env n'est PAS versionné : il est intact)
sudo -u dsi git checkout -- deploy/

# ou les conserver de côté
sudo -u dsi git stash
sudo -u dsi git pull --ff-only
sudo -u dsi git stash pop
```

Pour une mise à jour complète en une commande :

```bash
sudo bash /opt/dsi-infra/deploy/update-ubuntu.sh
```

Ce script fait déjà `git config core.fileMode false` puis
`git pull --ff-only --autostash`, puis les migrations, le build et le
redémarrage.

## 4. Ce que Git ne touchera jamais

- `code/backend/.env` : listé dans `.gitignore`.
- Les données PostgreSQL et Elasticsearch : hors dépôt.
- `/var/www/dsi-infra` : répertoire de déploiement, alimenté par `rsync`.
