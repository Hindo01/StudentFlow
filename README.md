# StudentFlow — Plateforme Collaborative Universitaire (Flask + Redis + WebSocket)

**StudentFlow** est une application web universitaire combinant **Technique Web** (HTML5, CSS3, JavaScript Vanilla, API REST) et **Big Data** (Redis comme base de donnees principale avec persistance **AOF**).

---

## 1. Fonctionnalites implementees

1. **Authentification & Securite** : inscription, connexion, deconnexion, hachage PBKDF2-SHA256, sessions stockees dans Redis avec TTL, cookies `HttpOnly`, protection CSRF (`X-CSRF-Token`) et controle d'acces aux projets.
2. **Profil etudiant** : consultation/modification des informations personnelles, changement de mot de passe, suppression de compte avec nettoyage propre.
3. **Gestion des projets** : CRUD complet, dates de debut/limite, permissions egalitaires pour tous les membres acceptes, calcul automatique de progression :
   $$\text{Progression} = \frac{\text{Nombre de taches terminees}}{\text{Nombre total de taches}} \times 100$$
4. **Invitations** : envoi par e-mail avec verification d'existence du compte, prevention des doublons (`project:<id>:pending_emails`), acceptation et refus.
5. **Gestion des membres** : depart libre avec notification aux autres membres ; les taches individuelles non terminees deviennent *sans responsable* et peuvent etre reprises par un camarade ; l'historique des taches terminees est conserve.
6. **Taches individuelles & collectives** : priorites (`basse`, `moyenne`, `haute`, `urgente`), statuts (`a_faire`, `en_cours`, `terminee`). Sur une tache collective, des qu'un membre la termine, elle passe a `terminee` pour tous.
7. **Commentaires** : ajout, lecture chronologique, modification et suppression limitees a l'auteur.
8. **Calendrier personnel** : vues **Mensuelle**, **Hebdomadaire** et **Quotidienne**, taches en retard et taches terminees via `ZRANGEBYSCORE`.
9. **Tableau de bord complet** : KPIs, prochaines echeances, liste des projets, notifications recentes et graphiques **Chart.js**.
10. **Notifications temps reel & persistantes** : diffusees via **Flask-SocketIO** (WebSocket) et conservees dans Redis (statut lu/non lu).

---

## 2. Architecture du projet

```text
StudentFlow/
├── backend/
│   ├── app.py                  # Factory Flask + SocketIO + routes des pages HTML
│   ├── config.py               # Chargement des variables (.env)
│   ├── database/redis_client.py# Connexion singleton redis-py
│   ├── models/                 # Schemas et cles Redis (keys.py + modeles CRUD)
│   ├── services/               # Logique metier (auth, projets, taches, calendrier, stats...)
│   ├── api/                    # Blueprints REST (/api/auth, /api/projects, /api/tasks...)
│   ├── realtime/socket_events.py # Rooms WebSocket authentifiees (`user:<id>`)
│   └── utils/                  # Reponses JSON, validateurs, decorateurs securite
├── frontend/
│   ├── html/                   # Pages HTML5 pures
│   ├── css/                    # Feuilles de style CSS3 modulaires (responsive)
│   ├── js/                     # Modules ES Vanilla JS (fetch, Chart.js, Socket.IO)
│   └── assets/logo.svg
├── redis/redis.conf            # Configuration Redis avec persistance AOF (`appendonly yes`)
├── tests/                      # Tests automatises pytest
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── .env.example
```

---

## 3. Modelisation des donnees dans Redis

Toutes les cles sont centralisees dans `backend/models/keys.py` :

| Structure Redis | Cles | Role |
|---|---|---|
| **Strings** | `seq:*`, `index:user:email:<email>`, `index:user:username:<username>`, `session:<token>` | Compteurs `INCR`, recherche $O(1)$ / unicite, sessions avec `SETEX` |
| **Hashes** | `user:<id>`, `project:<id>`, `invitation:<id>`, `task:<id>`, `comment:<id>`, `notification:<id>` | Stockage structure des entites |
| **Sets** | `users:all`, `project:<id>:members`, `user:<id>:projects`, `project:<id>:tasks`, `task:<id>:assignees`, `user:<id>:tasks`, `project:<id>:pending_emails`, `user:<id>:notifications:unread` | Relations N-N, verification d'appartenance $O(1)$ (`SISMEMBER`), anti-doublons, compteur non-lues (`SCARD`) |
| **Sorted Sets** | `user:<id>:deadlines`, `project:<id>:deadlines`, `task:<id>:comments`, `user:<id>:notifications`, `user:<id>:invitations:received` | Classement chronologique et requetes calendrier par plage (`ZRANGEBYSCORE`) |
| **Lists** | `project:<id>:activity` | Journal d'activite borne (`LPUSH` + `LTRIM 0 99`) |

---

## 4. API REST

- `/api/auth`: `POST /register`, `POST /login`, `POST /logout`, `GET /me`
- `/api/users`: `GET /profile`, `PUT /profile`, `PUT /password`, `DELETE /account`
- `/api/projects`: `GET ""`, `POST ""`, `GET /<pid>`, `PUT /<pid>`, `DELETE /<pid>`, `POST /<pid>/leave`
- `/api/invitations`: `GET /invitations`, `GET /projects/<pid>/invitations`, `POST /projects/<pid>/invitations`, `POST /invitations/<iid>/accept`, `POST /invitations/<iid>/decline`
- `/api/tasks`: `GET /tasks`, `GET /projects/<pid>/tasks`, `POST /projects/<pid>/tasks`, `POST /tasks/personal`, `GET /tasks/<tid>`, `PUT /tasks/<tid>`, `PATCH /tasks/<tid>/status`, `POST /tasks/<tid>/claim`, `DELETE /tasks/<tid>`
- `/api/comments`: `GET /tasks/<tid>/comments`, `POST /tasks/<tid>/comments`, `PUT /comments/<cid>`, `DELETE /comments/<cid>`
- `/api/calendar`: `GET /api/calendar?view=month|week|day&date=YYYY-MM-DD`
- `/api/notifications`: `GET /api/notifications`, `PATCH /api/notifications/<nid>/read`, `PATCH /api/notifications/read-all`
- `/api/statistics`: `GET /api/statistics/dashboard`
- `/api/health`: `GET /api/health` (verification serveur + `PING` Redis)

---

## 5. Installation et execution

### Option A — Avec Docker Compose (recommande)

```bash
cp .env.example .env
docker compose up --build -d
```

L'application est ensuite accessible sur `http://localhost:5000`, connectee a Redis 7 avec persistance AOF montee sur le volume `redis_data` (`/data/appendonly.aof`).

Pour arreter :
```bash
docker compose down
```

### Option B — En local (Python + Redis)

1. Creer et activer un environnement virtuel :
   ```bash
   python -m venv .venv
   # Windows PowerShell :
   .\.venv\Scripts\Activate.ps1
   ```
2. Installer les dependances :
   ```bash
   pip install -r requirements.txt
   ```
3. Configurer `.env` a partir de `.env.example` et demarrer un serveur Redis sur `localhost:6379`.
4. Lancer l'application :
   ```bash
   python -m backend.app
   ```

---

## 6. Tests

Lancer l'ensemble de la suite de tests unitaires et d'integration :

```bash
pytest -v
```
