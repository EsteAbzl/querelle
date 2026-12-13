[← Contrat d'API](README.md)

# auth

Connexion Google, comptes et jetons. Ne connaît rien des serveurs.

Jetons : [ADR-0008](../adr/0008-authentification-jwt.md). Scénario de connexion : [arc42 §6.3](../arc42/arc42-draft.md#63-authentification-connexion-google).

| Méthode | Route | Authentification | Succès |
| --- | --- | --- | --- |
| GET | `/api/auth/google/login` | — | 302 vers Google |
| GET | `/api/auth/google/callback` | — | 302 vers le front + cookie refresh |
| POST | `/api/auth/demo/login` | — | 201 (ou 200 avec `{username}`) + cookie refresh |
| POST | `/api/auth/refresh` | cookie refresh | 200 + access token |
| POST | `/api/auth/logout` | cookie refresh (facultatif) | 204 |
| GET | `/api/auth/me` | access token | 200 profil |
| PATCH | `/api/auth/me` | access token | 200 profil |
| GET | `/api/auth/.well-known/jwks.json` | — | 200 clés publiques |
| GET | `/api/auth/health` | — | 200 |

Les erreurs ont la forme `{"detail": "message"}` (422 : `detail` liste les champs invalides, format FastAPI).

## Parcours du front

1. Au chargement de la page : `POST /refresh`. 200 → l'utilisateur est connecté ; 401 → page de connexion.
2. Connexion : navigation vers `/google/login` (pas un `fetch`), ou `POST /demo/login`, puis `POST /refresh`.
3. `GET /me` : si `username` est `null`, page de choix du pseudo → `PATCH /me` → `POST /refresh` pour obtenir un access token qui porte le pseudo.
4. Environ 1 min avant l'expiration de l'access token (`expires_in`) : `POST /refresh`.
5. Déconnexion : `POST /logout`, puis oublier l'access token.

L'access token reste en mémoire (jamais dans `localStorage`) et part dans l'en-tête `Authorization: Bearer <access_token>`. Le refresh token n'est jamais visible par le JavaScript : le navigateur envoie le cookie tout seul.

## Cookie refresh

`refresh_token=<opaque>; HttpOnly; Secure; SameSite=Strict; Path=/api/auth; Max-Age=604800`

- Valable 7 jours, remplacé à chaque `POST /refresh` (rotation), effacé par `logout` ou par un refresh refusé.
- `Secure` : envoyé seulement en HTTPS, ou sur `http://localhost`.
- Plusieurs onglets peuvent appeler `/refresh` en même temps : pendant 10 s, l'ancien cookie donne encore un access token, sans nouveau cookie. Au-delà, sa réutilisation est traitée comme un vol : toute la session est révoquée (401).

## Access token (JWT RS256, 15 min)

| Claim | Contenu |
| --- | --- |
| `sub` | id de l'utilisateur (UUID) |
| `username` | pseudo, `""` tant qu'il n'est pas choisi |
| `iss` / `aud` | `querelle-auth` / `querelle` |
| `exp`, `iat`, `jti` | expiration, émission, identifiant unique |

Les autres services le vérifient avec `libs/common` (`CurrentUser`), à partir de `jwks.json`.

## Routes

### `GET /google/login` et `GET /google/callback`

Le front fait une **navigation** vers `/api/auth/google/login` (lien ou `window.location`), jamais un `fetch` : c'est le navigateur qui va chez Google et qui en revient.

- `login` : 302 vers Google. Pose aussi un cookie `google_login` (10 min, `Path=/api/auth/google`) qui garde le `state` et le `nonce` jusqu'au retour.
- `callback` : appelée par Google, jamais par le front. Vérifie la réponse de Google, crée le compte à la 1re connexion, pose le cookie refresh, puis 302 vers :
  - `/onboarding/username` si le pseudo n'est pas choisi ;
  - `/` sinon ;
  - `/login?error=google` en cas d'échec (refus de l'utilisateur, lien expiré, Google injoignable) : le front affiche « Connexion Google impossible, réessaie ».
- Les deux : 503 si le client OAuth Google n'est pas configuré (`GOOGLE_CLIENT_ID` vide).

Les redirections sont relatives : le front et l'API doivent être servis par la même adresse (Traefik, [ADR-0013](../adr/0013-tls-traefik.md)).

### `POST /demo/login`

Sans corps : crée un **nouveau** compte sans pseudo à chaque appel, ouvre sa session et pose le cookie refresh.

- 201 `{"needs_username": true}`

Avec `{"username": "alice"}` : ouvre une session sur le compte de démo de ce nom, créé par `python -m app.seed` (alice, bob). Seuls les comptes de démo du seed sont accessibles, jamais un compte Google ni un compte jetable.

- 200 `{"needs_username": false}`
- 404 si ce compte de démo n'existe pas (seed pas lancé) ; 422 si le pseudo ne respecte pas les règles (3 à 32 caractères parmi `A-Z a-z 0-9 _ -`)
- 404 si `AUTH_DEMO_LOGIN` n'est pas à `true` (désactivée par défaut, jamais en production).

### `POST /refresh`

- 200, avec `Cache-Control: no-store` :
  ```json
  {"access_token": "eyJ…", "token_type": "Bearer", "expires_in": 900}
  ```
  et un nouveau cookie refresh (sauf pendant les 10 s de grâce).
- 401 si le cookie est absent, inconnu, expiré ou révoqué : le cookie est effacé, il faut se reconnecter.

### `POST /logout`

Révoque la session (tous les refresh tokens de la même famille) et efface le cookie. Les autres sessions de l'utilisateur (autres navigateurs) restent ouvertes.

- 204, même sans cookie.
- L'access token en cours reste valable jusqu'à son expiration (15 min au plus) : le front doit l'oublier.

### `GET /me`

- 200 :
  ```json
  {"id": "01a269ac-…", "username": "raph", "created_at": "2026-12-12T09:54:20.986116Z"}
  ```
  `username` vaut `null` tant que le pseudo n'est pas choisi.
- 401 si l'access token est absent ou invalide ; 404 si le compte n'existe pas.

### `PATCH /me`

Choisit ou change le pseudo.

- Corps : `{"username": "raph"}`, 3 à 32 caractères parmi `A-Z a-z 0-9 _ -`. La casse compte : `Raph` et `raph` sont deux pseudos différents.
- 200 : le profil à jour, comme `GET /me`. L'access token garde l'ancien pseudo jusqu'au prochain `POST /refresh`.
- 409 si le pseudo est déjà pris ; 422 s'il ne respecte pas le format ; 401 / 404 comme `GET /me`.
- Les messages déjà envoyés gardent l'ancien pseudo : chat le copie dans chaque message ([ADR-0007](../adr/0007-postgresql-base-par-service.md)).

### `GET /.well-known/jwks.json`

Clé publique de signature, pour les autres services : `{"keys": [{"kty": "RSA", "n": "…", "e": "AQAB", "kid": "…", "alg": "RS256", "use": "sig"}]}`. `Cache-Control: max-age=300`.
