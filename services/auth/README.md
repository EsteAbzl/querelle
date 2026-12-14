# auth

Connexion Google, comptes, pseudo et jetons (JWT + refresh token). Routes : [contrat d'API](../../docs/api/auth.md). Choix des jetons : [ADR-0008](../../docs/adr/0008-authentification-jwt.md).

## Lancer avec Docker

Après les étapes 1 et 2 ci-dessous (`.env` et clé), migrations comprises :

```bash
docker compose up -d --build
```

auth répond alors derrière Traefik, sur https://localhost/api/auth. Pour le joindre aussi directement sur http://localhost:8001, ajouter `-f docker-compose.yml -f docker-compose.dev.yml` ([README racine](../../README.md#développer)).

## Lancer en local

Prérequis : [uv](https://docs.astral.sh/uv/), Docker, openssl. Toutes les commandes partent de la racine du dépôt, sauf indication contraire.

1. Variables d'environnement : copier l'exemple, puis remplacer les `change-me`.
   ```bash
   cp .env.example .env
   ```
2. Clé de signature des JWT (`secrets/jwt-private.pem`, jamais commitée ; le script ne remplace jamais une clé existante) :
   ```bash
   ./infra/scripts/gen-jwt-key.sh
   ```
3. PostgreSQL, publié sur `127.0.0.1:5433` :
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d postgres
   ```
   Au premier démarrage, [init.sh](../../infra/postgres/init.sh) crée l'utilisateur `auth` et les bases `auth_db` et `auth_test_db`. Il ne tourne que sur un volume vide : après un changement de `AUTH_DB_PASSWORD`, repartir de zéro avec `docker compose down -v` (efface les données).
4. Tables, puis serveur sur http://localhost:8001 (documentation interactive sur `/docs`) :
   ```bash
   cd services/auth
   uv run alembic upgrade head
   uv run uvicorn app.main:app --port 8001
   ```

Tests (base `auth_test_db`, recréée à chaque lancement) :

```bash
cd services/auth && uv run pytest
```

## Se connecter

Le cookie refresh est `Secure` : utiliser `http://localhost`, pas `http://127.0.0.1` ni une adresse du réseau.

### Avec Google

1. Sur https://console.cloud.google.com : créer un projet, puis **API et services > Écran de consentement OAuth** (type « Externe », s'ajouter comme utilisateur test).
2. **Identifiants > Créer des identifiants > ID client OAuth**, type « Application Web », URI de redirection autorisée : `https://localhost/api/auth/google/callback` (`PUBLIC_BASE_URL` + `/api/auth/google/callback`). Avec le frontend Vite (`npm run dev`), utiliser `http://localhost:5173/api/auth/google/callback` et définir `PUBLIC_BASE_URL=http://localhost:5173` dans `.env` ; Google autorise HTTP pour `localhost`.
3. Mettre l'ID et le code secret dans `.env` (`GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`), puis redémarrer auth. Pour Vite avec Docker Compose, définir dans `frontend/.env` les proxys vers Traefik (`DEV_AUTH_URL=https://localhost`, `DEV_CHAT_URL=https://localhost`, `DEV_REALTIME_URL=wss://localhost`). Pour utiliser le front servi par Compose, ouvrir https://localhost et garder `PUBLIC_BASE_URL=https://localhost`.

Sans client Google, auth démarre quand même : seules les routes Google répondent 503.

### Sans Google (démo)

Avec `AUTH_DEMO_LOGIN=true` dans `.env`, `POST /api/auth/demo/login` crée un compte à chaque appel. Jamais en production : n'importe qui peut créer des comptes.

`docker compose exec auth python -m app.seed` crée les comptes de démo `alice` et `bob` (idempotent) ; `POST /api/auth/demo/login` avec `{"username": "alice"}` s'y connecte. Voir les données de démo dans le [README](../../README.md#données-de-démo).

### Access token pour tester un autre service

Sans base ni connexion, pour appeler chat ou realtime à la main :

```bash
cd services/auth && uv run python -m app.dev_token --username raph
```

Puis `Authorization: Bearer <token>`. Le service appelé doit pouvoir joindre `http://localhost:8001/api/auth/.well-known/jwks.json`, et auth doit utiliser la même clé.

## Vérifier un access token dans un autre service

Avec `libs/common` :

```python
from querelle_common.auth import AccessTokenVerifier, CurrentUser

app.state.token_verifier = AccessTokenVerifier("http://localhost:8001/api/auth/.well-known/jwks.json")

@app.get("/servers")
async def list_servers(user: CurrentUser):  # 401 si le token est absent ou invalide
    ...
```

`user.user_id` (UUID) et `user.username` viennent du token.

## Limites connues

- Les migrations sont appliquées au démarrage du conteneur : correct tant qu'il n'y a qu'une instance d'auth.
- Une seule clé de signature : la changer déconnecte tout le monde (les access tokens en cours deviennent invalides, les refresh tokens restent bons).
- Le secret du cookie `google_login` est tiré au démarrage : redémarrer auth pendant une connexion Google la fait échouer (`/login?error=google`).
