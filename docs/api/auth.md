[← Contrat d'API](README.md)

# auth

> 🚧 **Brouillon**

Connexion Google, comptes et jetons. Ne connaît rien des serveurs.

| Méthode | Route | Remarque |
| --- | --- | --- |
| GET | `/api/auth/google/login` | — |
| GET | `/api/auth/google/callback` | compte créé à la 1re connexion |
| POST | `/api/auth/demo/login` | Crée un compte de démo sans Google et pose le cookie refresh ; le front enchaîne sur le choix du pseudo. Seulement si `AUTH_DEMO_LOGIN=true` (désactivée par défaut) |
| POST | `/api/auth/refresh` | Lit le cookie refresh, renvoie un access token (15 min) et pose un nouveau cookie refresh (rotation). Réutilisation d'un ancien token ⇒ session révoquée. |
| POST | `/api/auth/logout` | Révoque la session (famille de refresh tokens) et efface le cookie. |
| GET | `/api/auth/me` | — |
| PATCH | `/api/auth/me` (pseudo) | — |
| GET | `/api/auth/.well-known/jwks.json` | Clés publiques (identifiées par `kid`) pour les autres services |

Jetons : [ADR-0008](../adr/0008-authentification-jwt.md). Scénario de connexion : [arc42 §6.3](../arc42/arc42-draft.md#63-authentification-connexion-google).
