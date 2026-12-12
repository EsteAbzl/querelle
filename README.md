# querelle
Le réseau social des Hooligans (projet d'architecture logiciel et cloud-front)

## Documentation

Voir [docs/README.md](docs/README.md) : architecture (arc42), contrat d'API et ADR.

## Services

- [auth](services/auth/README.md) : connexion Google, comptes et jetons.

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

Puis `ws://localhost:8004/ws` (santé : http://localhost:8004/api/realtime/health). Pour un token valide, lancer aussi auth (`docker compose up -d --build auth realtime`, voir [son README](services/auth/README.md)). Tant que chat n'est pas dans le compose, `subscribe` répond `unavailable`.
