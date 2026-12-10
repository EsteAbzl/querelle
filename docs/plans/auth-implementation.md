[← Documentation](../README.md)

# Plan d'implémentation — service auth

> Plan de travail, pas une décision d'architecture. Toute divergence avec une ADR se règle dans l'ADR, pas ici.

Couvre les user stories **AUTH-01** (se connecter), **AUTH-02** (rester connecté), **AUTH-03** (se déconnecter), **ACC-01** (créer un compte) et **ACC-02** (modifier son pseudo).

auth est le premier service implémenté : il pose aussi le socle commun (étape 0) et la vérification des JWT utilisée par les autres services (étape 4).

## 0. Décisions de référence

| Sujet | Ce qui est imposé | Source |
| --- | --- | --- |
| Emplacement | `services/auth/`, code technique partagé dans `libs/common/` (jamais de modèle métier) | [ADR-0002](../adr/0002-monorepo.md) |
| Périmètre | Comptes et authentification uniquement ; ne connaît rien des serveurs | [ADR-0003](../adr/0003-decoupage-services.md) |
| Stack | Python 3.12+, FastAPI/uvicorn, SQLAlchemy 2 async, Alembic, Pydantic, pytest | [ADR-0004](../adr/0004-python-fastapi.md) |
| Base | `auth_db` sur l'instance PostgreSQL 18 partagée, identifiants propres à auth, migrations Alembic | [ADR-0007](../adr/0007-postgresql-base-par-service.md) |
| Connexion | Google OIDC (+ `state`), connexion de démo derrière `AUTH_DEMO_LOGIN=true` | [ADR-0008](../adr/0008-authentification-jwt.md) |
| Jetons | Access JWT RS256 15 min (`iss`, `aud`, `sub`, `username`, `exp`, `iat`, `jti`, en-tête `kid`) ; refresh opaque 7 j, haché, rotatif, famille révoquée en cas de réutilisation (grâce 10 s) | [ADR-0008](../adr/0008-authentification-jwt.md) |
| Cookie refresh | `HttpOnly; Secure; SameSite=Strict; Path=/api/auth` | [ADR-0008](../adr/0008-authentification-jwt.md) |
| Vérification ailleurs | Locale, via JWKS mis en cache ; code dans `libs/common` | [ADR-0008](../adr/0008-authentification-jwt.md) |
| Exposition | Traefik route `/api/auth/*` → auth (port 8001) ; Traefik ne vérifie pas les JWT ; même origine front/API | [ADR-0009](../adr/0009-reverse-proxy-traefik.md) |
| Observabilité | `/health`, logs JSON (`request_id`, `service`, `route`, `status`, `duration_ms`), `request_id` créé si absent | arc42 §8.2 |
| Données | `USER(id, google_sub UK, username UK, created_at)`, `REFRESH_TOKEN(id, user_id, family_id, token_hash, expires_at, used_at, revoked_at)` | arc42 §5.2 |

## 1. Structure cible

```
services/auth/
├── Dockerfile
├── pyproject.toml
├── alembic.ini
├── migrations/                 # Alembic
├── app/
│   ├── main.py                 # création de l'app, middlewares, routers
│   ├── config.py               # Settings (pydantic-settings), lecture du .env
│   ├── db.py                   # engine + session async
│   ├── models.py               # User, RefreshToken
│   ├── schemas.py              # DTO Pydantic (Me, TokenResponse, UsernameUpdate…)
│   ├── keys.py                 # chargement clé privée RS256, JWKS, kid
│   ├── tokens.py               # émission access token, génération/hachage refresh
│   ├── sessions.py             # rotation, détection de réutilisation, révocation de famille
│   ├── google.py               # client OIDC Authlib (enregistrement Google)
│   ├── cookies.py              # pose / effacement du cookie refresh
│   ├── dev_token.py            # émet un JWT de test pour les autres services (dev uniquement)
│   └── routers/
│       ├── google.py           # /google/login, /google/callback
│       ├── demo.py             # /demo/login (monté seulement si AUTH_DEMO_LOGIN)
│       ├── session.py          # /refresh, /logout
│       ├── me.py               # GET/PATCH /me
│       └── jwks.py             # /.well-known/jwks.json
└── tests/

libs/common/querelle_common/
├── config.py, logging.py, request_id.py, health.py   # template commun (arc42 §8.5)
└── auth/
    ├── jwks_client.py          # récupération + cache du JWKS, refetch sur kid inconnu
    ├── verify.py               # verify_access_token(token) -> Principal(user_id, username)
    └── fastapi.py              # dépendance `current_user` (en-tête Bearer)
```

Toutes les routes sont montées sous le préfixe `/api/auth` (Traefik ne réécrit pas le chemin : plus simple, et le `Path` du cookie correspond).

## 2. Configuration (`.env.example`)

| Variable | Défaut | Rôle |
| --- | --- | --- |
| `AUTH_DATABASE_URL` | — | `postgresql+asyncpg://auth:…@postgres:5432/auth_db` |
| `JWT_PRIVATE_KEY` (ou `JWT_PRIVATE_KEY_FILE`) | — | Clé RSA PEM, **jamais commitée** |
| `JWT_KID` | — | Identifiant de la clé courante |
| `JWT_ISSUER` / `JWT_AUDIENCE` | `querelle-auth` / `querelle` | Claims `iss` / `aud` |
| `ACCESS_TOKEN_TTL` | `900` | 15 min |
| `REFRESH_TOKEN_TTL` | `604800` | 7 j |
| `REFRESH_REUSE_GRACE` | `10` | Période de grâce multi-onglets (s) |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | vide | Vides ⇒ auth démarre, routes Google répondent 503 (arc42 §7.1) |
| `PUBLIC_BASE_URL` | `http://localhost:8080` | Construit le `redirect_uri` Google et la redirection finale vers le front |
| `SESSION_SECRET` | — | Signe le cookie de session Starlette qui porte `state` / `nonce` pendant la connexion Google |
| `AUTH_DEMO_LOGIN` | `false` | Active `/demo/login` ; avertissement journalisé au démarrage |

Fournir un script `infra/scripts/gen-jwt-key.sh` (`openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048`) et l'expliquer dans le README, avec la création du client OAuth Google.

## 3. Séquences

### 3.1. Première connexion

Le compte n'existe pas encore : auth le crée, puis l'utilisateur choisit son pseudo.

```mermaid
sequenceDiagram
    autonumber
    actor u as Utilisateur
    participant front as Front (SPA)
    participant auth as auth
    participant google as Google
    participant db as auth_db

    u->>front: clique « Se connecter avec Google »
    front->>auth: GET /api/auth/google/login
    auth-->>front: 302 vers Google + cookie de session (state, nonce)
    front->>google: connexion + consentement
    google-->>front: 302 vers /api/auth/google/callback?code&state
    front->>auth: GET /api/auth/google/callback?code&state
    auth->>google: échange du code (Authlib)
    google-->>auth: id_token (sub)
    auth->>auth: vérifie state, nonce, signature, aud
    auth->>db: google_sub inconnu → INSERT user (username NULL)
    auth->>db: INSERT refresh_token (nouvelle famille)
    auth-->>front: 302 vers /onboarding/username + cookie refresh
    front->>auth: POST /api/auth/refresh (cookie)
    auth->>db: rotation du refresh token
    auth-->>front: access token (username = "") + nouveau cookie
    u->>front: saisit son pseudo
    front->>auth: PATCH /api/auth/me {username} (Bearer)
    auth->>db: UPDATE user (409 si déjà pris)
    auth-->>front: 200 profil
    front->>auth: POST /api/auth/refresh (cookie)
    auth-->>front: access token avec username + nouveau cookie
    front-->>u: application
```

Avec la connexion de démo, les étapes 1 à 12 sont remplacées par `POST /api/auth/demo/login`, qui crée le compte (`google_sub = demo:<uuid>`) et pose le cookie refresh.

### 3.2. Connexion habituelle

Le compte existe. Au chargement de la page, le front tente d'abord de réutiliser la session ; il ne repasse par Google que si le cookie refresh est absent, expiré ou révoqué. Ensuite, les autres services vérifient le token sans appeler auth.

```mermaid
sequenceDiagram
    autonumber
    actor u as Utilisateur
    participant front as Front (SPA)
    participant auth as auth
    participant google as Google
    participant community as community (ou message, realtime)

    u->>front: ouvre l'application
    front->>auth: POST /api/auth/refresh (cookie, s'il existe)
    alt cookie refresh valide (moins de 7 jours)
        auth-->>front: access token + nouveau cookie
    else pas de cookie, expiré ou révoqué
        auth-->>front: 401
        front-->>u: page de connexion
        u->>front: « Se connecter avec Google »
        front->>auth: GET /google/login puis /google/callback (comme en 3.1)
        auth->>google: échange du code
        google-->>auth: id_token (sub)
        auth->>auth: google_sub connu → compte retrouvé, nouvelle famille
        auth-->>front: 302 vers / + cookie refresh
        front->>auth: POST /api/auth/refresh
        auth-->>front: access token + nouveau cookie
    end
    front->>auth: GET /api/auth/me (Bearer)
    auth-->>front: profil
    front->>community: GET /api/servers (Bearer)
    community->>community: current_user : vérifie le JWT avec la clé publique en cache (libs/common)
    community-->>front: 200
    Note over front,auth: ~1 min avant l'expiration (15 min), le front rappelle POST /api/auth/refresh
```

## 4. Étapes d'implémentation

Commits `feat(auth): …` / `feat(common): …` / `chore(infra): …` (ADR-0002).

### Étape 0 — Socle commun

`libs/common` ne contient que de la technique (ADR-0002).

- **Template de service** (arc42 §8.5) : structure `app/`, `pyproject.toml`, `Dockerfile`, entrypoint (migrations puis uvicorn), configuration pytest.
- **`libs/common`** : `config.py` (base pydantic-settings), `logging.py` (logs JSON : `request_id`, `service`, `route`, `status`, `duration_ms`), `request_id.py` (middleware : créé si absent, propagé), `health.py` (`/health`). Rien sur les jetons à ce stade (étape 4).
- **`docker-compose.yml`** : `traefik` (seul port publié, rate limiting par IP, socket Docker en lecture seule — ADR-0009), `postgres:18` avec volume nommé, `front`.
- **Init PostgreSQL** : un script crée **les trois bases et leurs utilisateurs** (`auth_db`, `community_db`, `message_db`, ADR-0007).
- **`.env.example`** et `.gitignore` / `.dockerignore` (clés, `.env`).
- **Fini quand** : `docker compose up` démarre Traefik, PostgreSQL et le front.

### Étape 1 — Squelette du service auth

- `services/auth` généré depuis le template ; service `auth` dans `docker-compose.yml` (port 8001, label Traefik `PathPrefix(/api/auth)`).
- `/health` vérifie la connexion à `auth_db`.
- **Fini quand** : `GET /api/auth/health` = 200 via Traefik.

### Étape 2 — Modèle de données

- Modèles SQLAlchemy + 1re migration Alembic :
  - `users` : `id uuid PK DEFAULT uuidv7()`, `google_sub text UNIQUE NOT NULL`, `username text UNIQUE NULL`, `created_at timestamptz` (pseudo nul tant qu'il n'est pas choisi ; unicité sensible à la casse).
  - `refresh_tokens` : colonnes d'arc42 §5.2 + `created_at` ; `token_hash` UNIQUE ; index sur `family_id`.
- Migration lancée au démarrage du conteneur (`alembic upgrade head` dans l'entrypoint).
- **Fini quand** : tests de migration up/down passent sur une base de test.

### Étape 3 — Clés et JWT

- `keys.py` : charge la clé privée, calcule la clé publique, expose le JWKS (`kty`, `n`, `e`, `kid`, `alg=RS256`, `use=sig`). Une seule clé dans le MVP : le JWKS publie une seule entrée, pas de procédure de rotation.
- `tokens.py` : `issue_access_token(user)` avec PyJWT (`jwt.encode(..., algorithm="RS256", headers={"kid": …})`), `jti` = uuid4 ; `username` = `""` si pseudo non choisi.
- Route `GET /api/auth/.well-known/jwks.json` (publique, `Cache-Control: max-age=300`).
- **Fini quand** : un token émis se vérifie avec le JWKS publié (test unitaire).

### Étape 4 — Vérification partagée dans `libs/common`

Interface utilisée par community, message et realtime.

- `JwksClient` : `GET http://auth:8001/api/auth/.well-known/jwks.json` (réseau interne), cache en mémoire (TTL 5 min), **refetch immédiat sur `kid` inconnu** (limité à 1 / 30 s pour éviter l'amplification), timeout 2 s ; si auth est indisponible, on continue avec les clés en cache.
- `verify_access_token(token) -> Principal(user_id, username)` : PyJWT, `algorithms=["RS256"]` **en dur** (refuse `none`/HS256), vérifie `iss`, `aud`, `exp` (leeway 30 s).
- `current_user` : dépendance FastAPI lisant `Authorization: Bearer` → 401 + `WWW-Authenticate: Bearer`.
- Fonction sans FastAPI réutilisable par realtime pour `{op: "auth"}` (le message WebSocket, pas d'en-tête).
- **Outil de dev** : commande `python -m app.dev_token --user-id … --username …` qui émet un JWT signé avec la clé locale (tests avant les étapes 5 et 6).
- **Fini quand** : tests du §6 « verify » au vert.

### Étape 5 — Sessions et refresh tokens

- Génération : `secrets.token_urlsafe(32)` ; stockage `sha256(token)` (token à haute entropie, pas besoin de bcrypt).
- `create_session(user)` : nouvelle `family_id`, 1er token.
- `rotate(raw_token)` dans **une transaction avec `SELECT … FOR UPDATE`** sur la ligne :
  1. inconnu, expiré ou `revoked_at` non nul → 401 ;
  2. `used_at` nul → marquer `used_at = now()`, créer le token suivant dans la même famille, émettre un access token ;
  3. `used_at` non nul et `now() - used_at ≤ 10 s` → grâce multi-onglets : émettre **un access token seul**, sans toucher au cookie (l'autre onglet a déjà fait poser le nouveau cookie, partagé par tout le navigateur) ;
  4. `used_at` non nul au-delà de 10 s → **réutilisation** : révoquer toute la famille (`revoked_at = now()`), journaliser `refresh_token_reuse_detected` (WARNING, `user_id`, `family_id`), 401.
- `revoke_family(raw_token)` pour la déconnexion (idempotent).
- `cookies.py` : pose `refresh_token` avec `HttpOnly; Secure; SameSite=Strict; Path=/api/auth; Max-Age=604800` ; effacement symétrique. `Secure` toujours actif, non configurable : sans TLS, l'application s'utilise sur `http://localhost`, que les navigateurs traitent comme sûr.
- Routes :
  - `POST /api/auth/refresh` → `200 {access_token, token_type: "Bearer", expires_in: 900}` + nouveau cookie ; 401 + cookie effacé sinon.
  - `POST /api/auth/logout` → révoque la famille, efface le cookie, 204 (même sans cookie).
- Pas de purge des tokens expirés dans le MVP (volume négligeable) : ils restent en base, refusés par la règle 1.
- **Fini quand** : tests du §6 « sessions » au vert, y compris deux `refresh` concurrents.

### Étape 6 — Connexion de démo

- `POST /api/auth/demo/login` : crée `User(google_sub="demo:<uuid4>", username=NULL)`, ouvre une session, pose le cookie, `201 {needs_username: true}`.
- Router monté **uniquement** si `AUTH_DEMO_LOGIN=true` (sinon 404, la route n'existe pas) ; log WARNING au démarrage.

### Étape 7 — Compte (`/me`)

- Dépendance `current_user` de `libs/common` (étape 4), puis relecture de l'utilisateur en base.
- `GET /api/auth/me` → `{id, username, created_at}` (`username` nul si non choisi).
- `PATCH /api/auth/me {username}` : validation Pydantic (3 à 32 caractères, `^[A-Za-z0-9_-]+$`) ; 409 si déjà pris (capturer `IntegrityError` sur l'index unique, pas de check-then-insert) ; 200 avec le profil.
- Le front enchaîne sur `POST /refresh` pour obtenir un JWT portant le nouveau `username` (ADR-0008).
- Rappel : les messages déjà écrits gardent l'ancien `author_username` (dénormalisation ADR-0007) — comportement assumé, documenté dans l'API.
- **Contrat d'API figé** à la fin de cette étape : `docs/api/auth.md` est complété (corps, codes d'erreur, cookie).

### Étape 8 — Connexion Google

- `GET /api/auth/google/login` :
  - 503 si `GOOGLE_CLIENT_ID` vide ;
  - `oauth.google.authorize_redirect(...)` d'**Authlib** : génère `state` et `nonce` et les range dans la session Starlette (`SessionMiddleware`, cookie signé par `SESSION_SECRET`, `https_only=True`, `same_site="lax"` — `Lax` obligatoire car le retour de Google est une navigation cross-site) ;
  - 302 vers `https://accounts.google.com/o/oauth2/v2/auth` (`response_type=code`, `scope=openid`, `redirect_uri={PUBLIC_BASE_URL}/api/auth/google/callback`). Pas de scope `email`/`profile` : on ne stocke que `sub` (arc42 §8.1).
- `GET /api/auth/google/callback?code&state` :
  1. `oauth.google.authorize_access_token(request)` (Authlib) : vérifie `state`, échange le code (timeout 2 s, arc42 §8.3) et valide l'`id_token` (signature, `iss`, `aud`, `exp`, `nonce`) ; erreur ⇒ 400 ;
  2. lit `sub` dans l'`id_token` ;
  3. upsert `User` par `google_sub` (`INSERT … ON CONFLICT DO NOTHING`) ;
  4. ouvre une session, pose le cookie refresh, 302 vers `/` (ou `/onboarding/username` si pseudo nul).
- Erreurs (refus de consentement, Google injoignable) → 302 vers `/login?error=…`, jamais de page JSON brute dans le navigateur.
- **Fini quand** : scénario arc42 §6.3 joué de bout en bout avec un vrai client OAuth (test manuel documenté) ; tests automatisés avec Google mocké (`respx`).

### Étape 9 — Documentation et finition

- README : génération de la clé, création du client OAuth Google, `AUTH_DEMO_LOGIN`, outil `dev_token`, et accès obligatoire par `http://localhost` (sinon le cookie `Secure` n'est pas envoyé).
- Amender ADR-0008 avec les choix du §8 (période de grâce, une seule clé), puis la passer en « Acceptée ».

## 5. Ordre et parallélisation

```mermaid
flowchart LR
    s0[0 Socle commun] --> s1[1 Squelette auth] --> s2[2 Modèle] --> s3[3 JWT/JWKS]
    s3 --> s4[4 libs/common verify]
    s4 --> autres[community / message / realtime]
    s4 --> s5[5 Sessions/refresh]
    s5 --> s6[6 Démo]
    s6 --> s7[7 /me + contrat figé]
    s5 --> s8[8 Google]
    s7 --> s9[9 Doc]
    s8 --> s9
```

| Jalon | Débloque |
| --- | --- |
| Étape 0 mergée | Template de service et bases pour les autres services |
| Étape 4 mergée | Vérification des JWT dans community, message, realtime (tokens via `dev_token`) |
| Étape 6 mergée | Vrais tokens via la connexion de démo |
| Étape 7 mergée | Contrat d'API auth figé |

## 6. Tests

| Niveau | Cas |
| --- | --- |
| Unitaires `tokens` / `verify` | claims présents ; signature d'une autre clé refusée ; `alg: none` et HS256 refusés ; `aud`/`iss` erronés refusés ; token expiré refusé ; `kid` inconnu → refetch JWKS |
| Sessions (base de test PostgreSQL réelle, pas SQLite : `FOR UPDATE`, `uuidv7()`) | rotation nominale ; réutilisation < 10 s ⇒ access token seul, cookie inchangé ; réutilisation > 10 s ⇒ famille révoquée et tous ses tokens refusés ; token expiré ; logout puis refresh ⇒ 401 ; deux refresh concurrents sur le même token ⇒ pas de double émission hors grâce |
| API | `/demo/login` absent si flag faux ; attributs du cookie (`HttpOnly`, `SameSite=Strict`, `Path`) ; `PATCH /me` 409 sur doublon, 422 sur format ; `/google/*` 503 sans client ; `state` invalide ⇒ 400 |
| Google (mocké avec `respx`) | 1re connexion crée le compte ; 2e connexion le retrouve ; `nonce` ou `aud` invalide ⇒ refus |
| Bout en bout, tant que les autres services n'existent pas | **service factice** dans le compose de test (une route FastAPI protégée par `current_user` de `libs/common`) : démo → pseudo → refresh → JWT accepté par le service factice ; logout → refresh 401 ; JWKS récupéré par le réseau interne |
| Bout en bout, au fil des services | le service factice est remplacé par community dès qu'il expose une route protégée, puis message et realtime (`{op: "auth"}`) |

## 7. Sécurité — liste de contrôle avant merge

- [ ] Clé privée absente du dépôt et de l'image (`.gitignore`, `.dockerignore`), uniquement dans le conteneur auth.
- [ ] Aucun refresh token ni access token dans les logs (filtrer cookies et en-tête `Authorization`).
- [ ] Algorithme RS256 imposé côté vérification.
- [ ] `SESSION_SECRET` fourni par `.env`, jamais commité.
- [ ] `AUTH_DEMO_LOGIN` à `false` par défaut et avertissement au démarrage.
- [ ] Outil `dev_token` absent de l'image de production (ou refusant de s'exécuter hors dev).
- [ ] Rate limiting Traefik actif sur `/api/auth/*` (ADR-0009), en particulier `/demo/login` et `/refresh`.

## 8. Choix d'implémentation (non couverts par les ADR)

Solution la plus simple retenue pour chaque point.

| Point | Choix | Étape |
| --- | --- | --- |
| Réponse pendant la période de grâce de 10 s | Access token seul, cookie inchangé : le nouveau cookie posé par le premier onglet est déjà partagé par tout le navigateur. | 5 |
| Claims du JWT lus par les autres services | `sub` (user_id) et `username` uniquement ; aucun autre claim métier sans ADR. | 4 |
| Règles du pseudo | 3 à 32 caractères `[A-Za-z0-9_-]`, unicité sensible à la casse (simple contrainte `UNIQUE`). | 2, 7 |
| Stockage du `state` OAuth | Géré par Authlib dans la session Starlette (cookie signé) : rien à coder ni à stocker en base. | 8 |
| Rotation de la clé de signature | Pas de rotation dans le MVP : une seule clé, identifiée par son `kid`. | 3 |
| Purge des refresh tokens expirés | Pas de purge dans le MVP. | 5 |

Ces choix sont reportés dans ADR-0008 (amendement, étape 9) et dans `docs/api/auth.md` (étape 7).
