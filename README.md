# DSI_INFRA — Supervision du trafic FAI

Application de supervision du trafic réseau pour **Zital** : suivi des sorties fibre
(**SFI**, **YAS**, **Orange**), de **Starlink** et des **VPN**, avec répartition par
filiale, classement des URL les plus visitées et des équipements les plus consommateurs.

Les données de trafic sont lues **à la volée dans Elasticsearch** (logs FortiGate
collectés par Filebeat). **Aucun historique de trafic n'est stocké en base** : PostgreSQL
ne contient que les comptes utilisateurs et le référentiel filiales → réseaux.

---

## Sommaire

- [Aperçu](#aperçu)
- [Pile technique](#pile-technique)
- [Fonctionnalités](#fonctionnalités)
- [Installation en local](#installation-en-local)
- [Configuration](#configuration)
- [Référentiel des filiales](#référentiel-des-filiales)
- [API](#api)
- [Tests](#tests)
- [Déploiement](#déploiement)
- [Structure du projet](#structure-du-projet)
- [Points d'attention](#points-dattention)

---

## Aperçu

| Page | Contenu |
|---|---|
| `/login` · `/register` | Connexion, inscription (rôle lecteur par défaut) |
| `/` — **Trafic FAI** | KPI, courbes par sortie, camembert de répartition, tableau des filiales |
| `/top/urls` — **URL visitées** | Camembert de répartition, barres par destination, classement détaillé |
| `/top` — **Top consommateurs** | Filiales classées par consommation, clic vers leurs équipements |
| `/top/filiales/:nom` | Équipements (IP / noms) de la filiale, recherche, graphique en barres |
| `/backoffice` — **Admin** | Connexion Elasticsearch, index et champs, test, libellés, couleurs |
| `/utilisateurs` — **Admin** | Rôles, activation/désactivation et mots de passe des comptes |

Thème sombre, actualisation automatique configurable (30 s par défaut), interface en
français.

---

## Pile technique

**Backend**

- Python 3.11+ / **FastAPI** 0.115
- **SQLAlchemy 2** + **Alembic** (migrations) + **PostgreSQL** (comptes et référentiel)
- **Elasticsearch** via `httpx` (agrégations uniquement, pas de client officiel)
- Authentification **JWT** (accès 15 min + refresh token httpOnly), mots de passe **Argon2**
- Rate limiting **SlowAPI**, validation **Pydantic v2**

**Frontend**

- **React 18** (JavaScript / JSX), **Vite 6**
- **Tailwind CSS 3**, **Recharts 2**
- **TanStack Query** (cache, rafraîchissement), **Axios**, **React Router 6**

---

## Fonctionnalités

### Trafic FAI

- Courbes d'évolution par sortie (SFI, YAS, Orange, Starlink, VPN) en Mbps.
- **Curseur d'intervalle** : fenêtre glissante de 1 h à 30 j, échelle logarithmique
  (1 h, 2 h, 3 h, 6 h, 12 h, 24 h, 2 j, 3 j, 7 j, 14 j, 30 j).
- **Zoom au glisser** sur le graphique, au point près ; pas de zoom par molette.
- Pas de temps adapté automatiquement (1 min sur 1 h → 1 j sur 30 j).
- Camembert de répartition du volume par sortie.

### Top consommateurs

- Filiales classées par consommation décroissante, avec part du total.
- Clic sur une filiale → page équipements (top 10 / 20 / 50).
- **Recherche par IP** (exacte ou préfixe : `172.25.57.`, `172.25.57`) **et par nom
  d'appareil** (fragment, insensible à la casse).
- Graphique en barres verticales, libellés horizontaux sur deux lignes.

### URL visitées

- Camembert avec liste détaillée (volume et part) sous le graphique.
- Barres verticales par destination, noms complets.

### Backoffice (admin)

- URL du cluster, index, chemins de champs, timeout, vérification TLS.
- Bouton **Tester la connexion** (utilise les valeurs du formulaire, même non enregistrées).
- Correspondance des interfaces Fortinet → libellés affichés.
- **Couleurs des courbes** par sortie (format `#RRGGBB`, validé côté serveur).
- Intervalle d'actualisation du frontend.

### Utilisateurs (admin)

- Liste des comptes : email, nom, rôle, état, dernière connexion.
- **Changer le rôle** (`admin` / `lecteur`) — un lecteur ne voit ni le backoffice
  ni cette page, et l'API refuse ses appels (403).
- **Réinitialiser un mot de passe** sans connaître l'ancien ; les sessions ouvertes
  du compte sont invalidées.
- **Désactiver / réactiver** un compte (un compte désactivé ne peut plus se connecter).
- **Changer son propre mot de passe** (tous les rôles, depuis cette page).
- Garde-fou : impossible de rétrograder ou désactiver le **dernier administrateur actif**,
  ce qui éviterait de se verrouiller dehors.

Les valeurs du backoffice sont stockées dans `app_settings` et **surchargent le `.env`**,
sans redémarrage de l'API.

---

## Installation en local

### Prérequis

- Python 3.11+
- Node.js 18+
- PostgreSQL 14+
- Accès réseau à un cluster Elasticsearch

### 1. Backend

```bash
cd code/backend
python3 -m venv .venv
source .venv/bin/activate        # Windows : .venv\Scripts\Activate.ps1
pip install -r requirements.txt

cp .env.example .env
# éditer .env : DATABASE_URL, JWT_SECRET, ES_URL, ES_API_KEY

alembic upgrade head             # crée les tables
python -m scripts.seed           # comptes de départ
python -m scripts.import_referentiel   # charge le CSV filiales → base

uvicorn app.main:app --reload --port 8000
```

API : <http://localhost:8000> · documentation : <http://localhost:8000/docs> ·
santé : <http://localhost:8000/health>



### 2. Frontend

```bash
cd code/frontend
npm install
cp .env.example .env
npm run dev                      # http://localhost:5173
```

Le proxy Vite redirige `/api` vers `http://localhost:8000` : aucune configuration CORS
n'est nécessaire en développement.

### 3. Build de production

```bash
cd code/frontend
npm run build                    # génère dist/
```

Le `dist/` doit être servi par un serveur web qui relaie `/api` vers FastAPI
(voir [Déploiement](#déploiement)).

---

## Configuration

Tout se règle dans `code/backend/.env` (voir `.env.example` pour la liste complète).

### Variables essentielles

| Variable | Rôle |
|---|---|
| `ENV` | `development` ou `production` (désactive `/docs`, active HSTS) |
| `DATABASE_URL` | PostgreSQL — comptes et référentiel |
| `FRONTEND_ORIGIN` | **Origine publique du site** (CORS + cookies) |
| `JWT_SECRET` | Secret de signature (≥ 16 caractères) |
| `ES_URL`, `ES_API_KEY` | Cluster Elasticsearch |
| `ES_INDEX_TRAFFIC`, `ES_INDEX_URLS`, `ES_INDEX_DEVICES` | Index à interroger |
| `FILIALES_CSV_PATH` | Chemin du CSV de référentiel (vide → automatique) |

Générer un secret :

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
```

### Champs Elasticsearch

Par défaut, l'application vise les logs **Filebeat / Fortinet en ECS** :

```env
ES_INDEX_TRAFFIC=filebeat-*
ES_INDEX_URLS=filebeat-*
ES_INDEX_DEVICES=filebeat-*

ES_TIMESTAMP_FIELD=@timestamp
ES_LINK_FIELD=observer.egress.interface.name
ES_IN_FIELD=destination.bytes
ES_OUT_FIELD=source.bytes
ES_URL_FIELD=destination.address
ES_DEVICE_FIELD=source.ip
ES_IP_FIELD=source.ip
ES_HOSTNAME_FIELD=fortinet.firewall.srcname
ES_SRC_INTERFACE_FIELD=observer.ingress.interface.name
ES_TYPE_FIELD=fortinet.firewall.type
```

Ces valeurs sont modifiables depuis le backoffice. En cas d'erreur `503`, utiliser
**Tester la connexion** : le test liste les index résolus et les champs manquants.

Règles utiles :

- un champ `text` s'agrège via son sous-champ `.keyword` (vérifier le mapping) ;
- le champ de date doit être celui réellement stocké (`@timestamp` ici) ;
- `ES_VERIFY_SSL=false` si le certificat du cluster est auto-signé.

---

## Référentiel des filiales

Les filiales ne sont **pas** déduites des logs (le FortiGate ne remonte aucun nom de
site) : elles viennent d'un fichier fourni par l'exploitation, chargé en base.

**`reseaux_filiales.csv`** (racine du dépôt) :

```
id_filiale;filiale;id_reseau;ip
1;SFI;12;172.22.65.0/24
...
```

Import :

```bash
cd code/backend
python -m scripts.import_referentiel            # idempotent
python -m scripts.import_referentiel --reset    # repart de zéro
```

Le script remplit trois tables : `filiales`, `reseaux`, `reseau_filiale`. Les **adresses IP
des équipements ne sont pas stockées** : elles sont lues dans Elasticsearch et filtrées
par les réseaux de la filiale.

**Après une modification du CSV**, deux choix :

```bash
python -m scripts.import_referentiel && systemctl restart dsi-infra-api
```

ou simplement redémarrer l'API (le référentiel est rechargé au démarrage depuis la base).

---

## API

Base : `/api/v1` · authentification : `Authorization: Bearer <token>`

### Authentification

| Méthode | Route | Description |
|---|---|---|
| POST | `/auth/register` | Inscription (rôle lecteur forcé) |
| POST | `/auth/login` | Connexion |
| POST | `/auth/refresh` | Rotation du refresh token |
| POST | `/auth/logout` | Déconnexion |
| GET | `/auth/me` | Compte courant |

### Trafic

| Méthode | Route | Description |
|---|---|---|
| GET | `/traffic/timeseries` | Courbe par sortie ou par filiale |
| GET | `/traffic/summary` | Totaux par sortie (camembert) |
| GET | `/traffic/filiales` | Trafic entrant/sortant par filiale |
| GET | `/traffic/top` | Top N des filiales |
| GET | `/top/urls` | Top N des URL (par requêtes) |
| GET | `/top/devices` | Top N des équipements (par volume) |

Paramètres communs : `from`, `to` (ISO 8601), `hours` (fenêtre glissante en heures),
`direction` = `in|out|total`, `dimension` = `link|filiale`, `limit` = 1..100.
`/top/devices` accepte en plus `segment` (filiale), `search` (IP ou nom).

### Paramètres

| Méthode | Route | Accès |
|---|---|---|
| GET | `/settings/public` | tout compte connecté |
| GET · PUT | `/settings` | admin |
| POST | `/settings/check-elasticsearch` | admin |
| GET | `/settings/discover` | admin |

---

## Tests

```bash
cd code/backend
pytest -q
```

28 tests couvrent l'authentification, l'inscription, les formats de réponse, les filtres,
les limites et les erreurs. Ils forcent le mode démonstration : **aucun Elasticsearch
n'est requis**.

---

## Déploiement

Procédure Ubuntu complète : **[`deploy/README.md`](deploy/README.md)**

```bash
sudo mkdir -p /opt && cd /opt
sudo git clone <URL_DU_DEPOT> dsi-infra
cd dsi-infra/code/backend && sudo cp .env.example .env && sudo nano .env
cd /opt/dsi-infra && sudo bash deploy/install-ubuntu.sh dsi.exemple.mg
```

Architecture : Nginx sert le build React et relaie `/api` vers uvicorn
(`127.0.0.1:8000`), lui-même en service systemd.

Mise à jour : `sudo bash deploy/update-ubuntu.sh`

---

## Structure du projet

```
DSI_INFRA/
├─ deploy/                        # scripts et configuration de déploiement
│  ├─ install-ubuntu.sh
│  ├─ update-ubuntu.sh
│  ├─ dsi-infra-api.service
│  ├─ nginx-dsi-infra.conf
│  └─ README.md
├─ reseaux_filiales.csv           # référentiel filiales → réseaux (source)
└─ code/
   ├─ backend/
   │  ├─ app/
   │  │  ├─ api/v1/endpoints/     # auth, traffic, top, settings
   │  │  ├─ core/                 # config, deps, sécurité, rate limit
   │  │  ├─ models/               # user, referential, setting
   │  │  ├─ repositories/         # traffic (Elasticsearch), users
   │  │  ├─ schemas/              # Pydantic
   │  │  └─ services/             # auth, traffic, filiale, settings
   │  ├─ alembic/versions/        # migrations
   │  ├─ scripts/                 # seed, reset, import_referentiel
   │  └─ tests/
   └─ frontend/
      └─ src/
         ├─ pages/                # Login, Register, TrafficDashboard,
         │                        # TopConsumers, TopUrls, FilialeEquipments, Backoffice
         ├─ components/           # charts/, layout/, ui/
         ├─ services/             # api, auth, traffic, settings
         ├─ hooks/                # useAuth, useSettings
         └─ lib/                  # format, queryClient
```

---

## Points d'attention

- **Aucun historique de trafic en base.** PostgreSQL ne contient que les comptes et le
  référentiel. Toute la donnée de volume vient d'Elasticsearch à chaque requête.
- **Un seul worker uvicorn recommandé.** Le référentiel est mis en cache par processus
  (`lru_cache`) et le rate-limit est en mémoire : plusieurs workers dupliqueraient ces
  états. Pour scaler, prévoir un cache partagé (Redis).
- **`FRONTEND_ORIGIN` doit correspondre exactement à l'URL publique** : le CORS et le
  cookie de rafraîchissement (`SameSite=Strict`) en dépendent.
- **HTTPS nécessaire en production** : HSTS est activé et les cookies exigent un contexte
  sécurisé.
- **Noms d'équipements incomplets.** Le nom d'un poste vient du champ
  `fortinet.firewall.srcname`. Quand le FortiGate n'a pas résolu la machine, il y recopie
  l'IP : certains sites n'affichent donc que des adresses IP. La couverture varie d'un
  sous-réseau à l'autre et se corrige côté FortiGate (résolution DNS), pas dans le code.
- **Le `.env` n'est jamais versionné** (secret JWT, clé Elasticsearch). Le fichier
  `.env.example` sert de modèle.
