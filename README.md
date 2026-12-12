# querelle
Le réseau social des Hooligans (projet d'architecture logiciel et cloud-front)

## Documentation

Voir [docs/README.md](docs/README.md) : architecture (arc42), contrat d'API et ADR.

## Services

- [auth](services/auth/README.md) : connexion Google, comptes et jetons.

## Lancer le frontend (WIP)

Le frontend est en cours de développement : seul le squelette Vue est en place, sans backend.

```bash
docker build -t querelle-front --build-arg VITE_API_URL=http://localhost:8080 ./frontend
docker run --rm -p 3000:3000 querelle-front
```

Puis ouvrir http://localhost:3000.

`VITE_API_URL` est injectée au moment du build : il faut reconstruire l'image pour la changer.

Sans Docker (Node.js 26), avec rechargement à chaud sur http://localhost:5173 :

```bash
cd frontend
echo "VITE_API_URL=http://localhost:8080" > .env
npm install
npm run dev
```

## Lancer realtime (WIP)

Service WebSocket ([contrat](docs/api/realtime.md)). Redis démarre avec lui :

```bash
docker compose up --build realtime
```

Puis `ws://localhost:8004/ws` (santé : http://localhost:8004/api/realtime/health). Pour un token valide, lancer aussi auth (`docker compose up -d --build auth realtime`, voir [son README](services/auth/README.md)). Tant que chat n'est pas dans le compose, `subscribe` répond `unavailable`.
