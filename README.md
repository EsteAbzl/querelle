# querelle
Le réseau social des Hooligans (projet d'architecture logiciel et cloud-front)

## Documentation

Voir [docs/README.md](docs/README.md) : architecture (arc42), contrat d'API et ADR.

## Services

- [auth](services/auth/README.md) : connexion Google, comptes et jetons.
- chat : serveurs, membres, invitations, channels et messages ([contrat](docs/api/chat.md)).
- realtime : WebSocket qui pousse les événements aux clients ([contrat](docs/api/realtime.md)).

## Lancer le projet

Prérequis : Docker (avec Compose) et openssl. Les ports 80 et 443 doivent être libres.

```bash
cp .env.example .env              # puis remplacer les « change-me »
./infra/scripts/gen-jwt-key.sh    # clé de signature des JWT, jamais commitée
docker compose up -d --build
```

Puis ouvrir https://localhost. Le certificat est auto-signé ([ADR-0013](docs/adr/0013-tls-traefik.md)) : le navigateur affiche un avertissement, à accepter une fois. Les routes de l'API répondent 404 pendant les quelques secondes où les services démarrent.

Pour se connecter :

- sans compte Google : mettre `AUTH_DEMO_LOGIN=true` dans `.env` (démo uniquement) ;
- avec Google : créer un client OAuth et renseigner `GOOGLE_CLIENT_ID` et `GOOGLE_CLIENT_SECRET`, voir [services/auth](services/auth/README.md#avec-google).

Traefik est le seul conteneur publié ([ADR-0009](docs/adr/0009-reverse-proxy-traefik.md)) : il sert le front, route `/api/...` vers auth et chat et `/ws` vers realtime, et limite le nombre de requêtes par adresse IP. PostgreSQL, Redis et les routes `/internal/...` restent sur le réseau Docker.

Arrêter : `docker compose down` (ajouter `-v` pour effacer aussi les données). Un volume PostgreSQL créé avant l'ajout de chat n'a pas la base `chat_db` : le recréer avec `docker compose down -v`.

## Développer

`docker-compose.dev.yml` publie en plus les ports des services sur cette machine : auth `8001`, chat `8002`, realtime `8004`, PostgreSQL `5433`, Redis `6380`.

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d --build
```

Front avec rechargement à chaud (Node.js 26), sur http://localhost:5173 :

```bash
cd frontend
npm install
npm run dev
```

Le front appelle l'API par des URL relatives (`/api/...`, `/ws`, [ADR-0011](docs/adr/0011-front-vue-typescript.md)). Le serveur Vite les redirige vers auth (`localhost:8001`), chat (`localhost:8002`) et realtime (`localhost:8004`) ; pour changer ces adresses, copier `frontend/.env.example` en `frontend/.env`.

### Données de démo

Une fois auth et chat démarrés (leurs migrations s'appliquent au démarrage), avec `AUTH_DEMO_LOGIN=true` dans `.env` :

```bash
docker compose exec auth python -m app.seed   # comptes alice et bob
docker compose exec chat python -m app.seed   # serveur Demo
```

Crée, s'ils n'existent pas, les comptes de démo `alice` et `bob`, et un serveur « Demo » : `alice` admin, `bob` membre, les channels `general` (75 messages, de quoi tester « charger les plus anciens »), `random` (10) et `dev` (vide), et l'invitation `DEMOCODE`. Les relancer ne change rien ; ils recréent seulement ce qui a été supprimé depuis (membre exclu, serveur supprimé). Rien n'est écrit en production : les commandes se lancent à la main.

Pour y entrer, dans la console du navigateur (front lancé avec `npm run dev`), puis recharger la page :

```js
await (await import('/src/api/auth.ts')).demoLogin('alice')   // ou 'bob'
```

C'est une vraie session (cookie refresh) : elle survit au rechargement. Pour être alice et bob en même temps, utiliser une fenêtre privée. On peut aussi entrer avec son propre compte et rejoindre Demo avec le code `DEMOCODE`.

Si le seed d'auth répond que `alice` est déjà pris, un compte ordinaire a choisi ce pseudo : repartir d'une base vide avec `docker compose down -v`.

Santé des services : `docker compose ps`, ou http://localhost:8001/api/auth/health, http://localhost:8002/api/chat/health et http://localhost:8004/api/realtime/health.

Lancer un service hors de Docker et ses tests : voir [services/auth](services/auth/README.md).

## Observer

### Logs

Une ligne JSON par message de log (`service`, `request_id`, `message`…) ; chaque requête HTTP donne une ligne `"message": "request"` avec `route`, `status` et `duration_ms`.

Chaque réponse renvoie son `request_id` dans l'en-tête `X-Request-ID` (onglet Réseau du navigateur). Pour un message envoyé, le même `request_id` apparaît dans la requête de chat, puis dans la ligne `event_relayed` de realtime ([arc42 §8.2](docs/arc42/arc42-draft.md#82-observabilité)).

```bash
docker compose logs -f chat realtime
docker compose logs chat | grep '"status": 5'   # erreurs serveur
docker compose logs | grep <request_id>         # suivre une action
```
