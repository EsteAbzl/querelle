# querelle
Le réseau social des Hooligans (projet d'architecture logiciel et cloud-front)

## Documentation

Voir [docs/README.md](docs/README.md) : architecture (arc42), contrat d'API et ADR.

## Services

- [auth](services/auth/README.md) : connexion Google, comptes et jetons.
- chat : serveurs, membres, invitations, channels et messages ([contrat](docs/api/chat.md)).
- realtime : WebSocket qui pousse les événements aux clients ([contrat](docs/api/realtime.md)).

## Lancer le frontend (WIP)

Le front appelle l'API par des URL relatives (`/api/...`, `/ws`) : en production, Traefik sert le front et l'API sur la même origine ([ADR-0011](docs/adr/0011-front-vue-typescript.md)). Le build ne demande donc aucune variable.

En développement (Node.js 26), avec rechargement à chaud sur http://localhost:5173 :

```bash
cd frontend
npm install
npm run dev
```

Le serveur Vite redirige `/api/auth` vers auth (`localhost:8001`), les autres `/api` vers chat (`localhost:8002`) et `/ws` vers realtime (`localhost:8004`). Pour changer ces adresses, copier `frontend/.env.example` en `frontend/.env`.

Image Docker seule (sans Traefik, l'interface s'affiche mais les appels à l'API échouent) :

```bash
docker build -t querelle-front ./frontend
docker run --rm -p 3000:3000 querelle-front
```

## Lancer realtime (WIP)

Service WebSocket ([contrat](docs/api/realtime.md)). Redis démarre avec lui :

```bash
docker compose up --build realtime
```

Puis `ws://localhost:8004/ws` (santé : http://localhost:8004/api/realtime/health). Pour un token valide et des `subscribe` acceptés, lancer aussi auth et chat (voir ci-dessous).

## Lancer chat (WIP)

API REST des serveurs, membres, invitations, channels et messages ([contrat](docs/api/chat.md)). PostgreSQL et Redis démarrent avec lui ; ses migrations s'appliquent au démarrage :

```bash
docker compose up --build chat
```

Santé : http://localhost:8002/api/chat/health. Les routes `/api` demandent un access token d'auth : pour tout lancer ensemble, `docker compose up -d --build auth chat realtime`.

`.env` doit contenir `CHAT_DB_PASSWORD` (voir `.env.example`). Un volume PostgreSQL créé avant l'ajout de chat n'a pas la base `chat_db` : le recréer avec `docker compose down -v` (efface les données locales).
