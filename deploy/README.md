# Déploiement Ubuntu — DSI_INFRA / FAI Monitoring

Procédure de mise en production sur un serveur **Ubuntu 22.04 / 24.04**.
Architecture cible :

```
Navigateur ──► Nginx :80  ──► /var/www/dsi-infra   (build React)
                     └──────► /api  ─► 127.0.0.1:8000  (uvicorn + FastAPI)
                                              └────► PostgreSQL (comptes + référentiel)
                                              └────► Elasticsearch (données de trafic)
```

| Élément | Rôle |
|---|---|
| `install-ubuntu.sh` | installation complète, idempotente |
| `update-ubuntu.sh` | mise à jour après `git pull` |
| `dsi-infra-api.service` | unité systemd de l'API |
| `nginx-dsi-infra.conf` | site Nginx (SPA + proxy `/api`) |

---

## 1. Ce dont tu as besoin avant de commencer

1. Un serveur Ubuntu avec **sudo**.
2. Le dépôt accessible depuis le serveur (`git clone` par HTTPS ou SSH).
3. L'**URL Elasticsearch** et sa **clé API**, joignables **depuis le serveur**
   (c'est le point à vérifier en premier : `curl -k https://IP:9200`).
4. Un nom de domaine ou une IP pour `server_name`.

> Le `.env` du backend **n'est pas versionné** (volontairement : il contient le secret
> JWT et la clé Elasticsearch). Il faut le créer sur le serveur — c'est l'étape 3.

---

## 2. Récupérer le projet

```bash
sudo mkdir -p /opt && cd /opt
sudo git clone <URL_DU_DEPOT> dsi-infra
```

> La branche du dépôt s'appelle **`master`** (pas `main`).

---

## 3. Configurer le backend (`.env`)

C'est **l'étape critique**. Crée le fichier depuis le modèle :

```bash
cd /opt/dsi-infra/code/backend
sudo cp .env.example .env
sudo nano .env
```

Les quatre valeurs qui changent en production :

```env
ENV=production

# PostgreSQL local (mot de passe choisi à l'étape 3 bis)
DATABASE_URL=postgresql+psycopg://dsi_app:TON_MOT_DE_PASSE@localhost:5432/dsi_infra

# Origine publique du SITE (pas du serveur) : sert au CORS et aux cookies.
# Accès par IP : FRONTEND_ORIGIN=http://192.168.1.50  (sans slash final)
FRONTEND_ORIGIN=http://dsi.exemple.mg

# Secret JWT : à générer, jamais réutiliser celui de dev
JWT_SECRET=...

# Elasticsearch
ES_URL=
ES_API_KEY=
ES_VERIFY_SSL=true

# Index et champs RÉELS de ton cluster
ES_INDEX_TRAFFIC=filebeat-*
ES_INDEX_DEVICES=filebeat-*
ES_INDEX_URLS=filebeat-*
ES_LINK_FIELD=observer.egress.interface.name
ES_IN_FIELD=source.bytes
ES_OUT_FIELD=destination.bytes
ES_IP_FIELD=source.ip
ES_HOSTNAME_FIELD=fortinet.firewall.srcname
ES_SRC_INTERFACE_FIELD=observer.ingress.interface.name

# Référentiel des filiales (fichier à la racine du dépôt)
FILIALES_CSV_PATH=/opt/dsi-infra/reseaux_filiales.csv
```

Générer le secret :

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
```

Puis verrouiller le fichier (il contient des secrets) :

```bash
sudo chown dsi:www-data .env
sudo chmod 640 .env
```

### 3 bis. Mot de passe PostgreSQL

Le script crée le rôle `dsi_app` avec un **mot de passe aléatoire** et l'affiche une seule
fois. Reporte-le dans le `DATABASE_URL` du `.env`. Pour le changer ensuite :

```bash
sudo -u postgres psql -c "ALTER ROLE dsi_app PASSWORD 'TON_MOT_DE_PASSE';"
```

---

## 4. Lancer l'installation

```bash
cd /opt/dsi-infra

# Accès par IP, port 8080 (si le port 80 est déjà utilisé sur le serveur)
sudo bash deploy/install-ubuntu.sh

# Choisir le port
sudo bash deploy/install-ubuntu.sh _ 8090

# Choisir le port ET l'adresse d'écoute (si le serveur a plusieurs IP)
sudo bash deploy/install-ubuntu.sh _ 8090 172.27.28.60

# Changer aussi le port interne de l'API (si 8000 est déjà pris)
sudo bash deploy/install-ubuntu.sh _ 8080 "" 8100

# Nom de domaine sur le port 80
sudo bash deploy/install-ubuntu.sh dsi.exemple.mg 80
```

Arguments : `<domaine_ou_->_> <port_http> <adresse_ecoute_ou_rien> <port_api>`.

**Le port interne de l'API** (4e argument, `8100` par défaut) est important : beaucoup
de serveurs ont déjà une autre application sur `8000`. Nginx relaie `/api` vers ce port.
Si une autre application écoute sur `8000`, sans ce réglage ton site renverrait
`{"detail":"Not Found"}` — la requête partirait vers la mauvaise API.

Vérifier ce qui écoute déjà :

```bash
sudo ss -tlnp | grep -E ':(80|8080|8000|8100) '
```

Sans adresse, Nginx écoute sur **toutes** les interfaces — c'est le cas le plus
courant et le plus simple.

> **IP et port sont indépendants.** L'IP (`172.27.28.25`) est celle de la machine,
> fixée par le réseau ; le port (`8080`, `8090`…) est ton choix. Changer de port ne
> demande pas de changer d'IP.

Pense à ouvrir le port choisi dans le pare-feu :

```bash
sudo ufw allow 8080/tcp
```

`FRONTEND_ORIGIN` du `.env` doit contenir **l'URL complète avec le port** :

```env
FRONTEND_ORIGIN=http://172.27.28.25:8080
```

> Le site Nginx par défaut n'est plus supprimé : si une autre application occupe déjà
> le port 80 sur ce serveur, elle continue de fonctionner.

Le script enchaîne :

1. paquets (`python3-venv`, PostgreSQL, Nginx, Node 20, git) ;
2. utilisateur système `dsi` + droits sur `/opt/dsi-infra` ;
3. rôle et base PostgreSQL `dsi_infra` ;
4. `.venv` + `pip install -r requirements.txt` ;
5. `alembic upgrade head` puis import du référentiel filiales ;
6. `npm ci` + `npm run build` → copie dans `/var/www/dsi-infra` ;
7. service systemd `dsi-infra-api` (activé au démarrage) ;
8. site Nginx sur le port choisi (activé au démarrage).

> **Premier lancement** : le script crée le `.env` puis **s'arrête** pour que tu le
> complètes (clé Elasticsearch notamment). Édite-le puis relance exactement la même
> commande : tout reprend là où il s'était arrêté.

À la fin :

```bash
systemctl status dsi-infra-api
curl http://127.0.0.1:8000/health
curl -I http://<IP_DU_SERVEUR>/
```

---

## 5. Créer le compte administrateur

```bash
cd /opt/dsi-infra/code/backend
sudo -u dsi .venv/bin/python -m scripts.seed
```

Comptes créés : `admin@zital.mg` / `Admin@1234` (admin) et `lecteur@zital.mg` /
`Zital@1234` (lecteur). **Change les mots de passe immédiatement** — l'application n'a
pas d'écran de changement de mot de passe, donc passe par une mise à jour en base ou
supprime le seed après la première connexion.

---

## 6. HTTPS (fortement recommandé)

`ENV=production` active HSTS, et les cookies de session sont `SameSite=Strict` : il faut
du HTTPS pour que la connexion fonctionne depuis un navigateur distant.

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d dsi.exemple.mg
```

Certbot réécrit le bloc Nginx et installe le renouvellement automatique.

---

## 7. Mettre à jour

```bash
sudo bash /opt/dsi-infra/deploy/update-ubuntu.sh
```

Le script fait `git pull`, réinstalle les dépendances, applique les migrations, rebuild le
frontend et redémarre l'API. Le `.env` et le CSV de référentiel ne sont jamais écrasés.

---

## 8. Vérifications et dépannage

| Symptôme | Cause probable | Action |
|---|---|---|
| 502 sur `/api` | l'API ne tourne pas | `journalctl -u dsi-infra-api -n 50` |
| 503 « Elasticsearch indisponible » | cluster injoignable depuis le serveur | `curl -k -H "Authorization: ApiKey …" https://IP:9200` |
| Page blanche | build frontend pas copié | `ls /var/www/dsi-infra` puis relancer l'étape 6 |
| Connexion impossible mais API OK | `FRONTEND_ORIGIN` ne correspond pas à l'URL du navigateur | corriger `.env`, `systemctl restart dsi-infra-api` |
| Les filiales sont vides | CSV non trouvé | vérifier `FILIALES_CSV_PATH` |
| Erreur 504 sur les tops | agrégation longue | `proxy_read_timeout` déjà à 120 s dans le Nginx fourni |

Commandes utiles :

```bash
sudo journalctl -u dsi-infra-api -f          # logs API
sudo tail -f /var/log/nginx/error.log        # logs Nginx
sudo -u dsi /opt/dsi-infra/code/backend/.venv/bin/pytest -q   # tests
```

---

## 9. Points d'attention spécifiques à ce projet

- **Un seul worker uvicorn.** Le référentiel filiales est mis en cache par processus
  (`lru_cache`) et le rate-limit SlowAPI est en mémoire. Passer à `--workers 2` dupliquerait
  les compteurs ; si tu veux scaler, il faut d'abord un cache partagé (Redis).
- **Les index et champs Elasticsearch du `.env` doivent correspondre au cluster réel.**
  Ceux fournis ici visent `filebeat-*` ; les valeurs par défaut du code (`fai-traffic-*`)
  ne verront rien. Le backoffice permet de les corriger sans redémarrage.
- **Pas d'historique en base** : PostgreSQL ne contient que les comptes et le référentiel
  (`filiales`, `reseaux`, `reseau_filiale`). Le référentiel est rechargé au démarrage ;
  après une modification du CSV, `systemctl restart dsi-infra-api` suffit.
- **Le CSV de référentiel** (`reseaux_filiales.csv`) est versionné à la racine ; chemins
  résolus par `FILIALES_CSV_PATH` ou, à défaut, par rapport au code.
