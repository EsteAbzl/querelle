[← Contrat d'API](README.md)

# auth-service

> 🚧 **Brouillon**

> ⚠️ Incohérences non tranchées (mode de connexion) — voir [arc42 §11.2](../arc42/arc42-draft.md#112-points-ouverts).

Connexion (Google ⟷ pseudo + mot de passe), comptes et jetons. Ne connaît rien des serveurs.

| Méthode | Route | Remarque |
| --- | --- | --- |
| GET | `/api/auth/google/login` | *(option : Google)* |
| GET | `/api/auth/google/callback` | compte créé à la 1re connexion *(option : Google)* |
| POST | `/api/auth/refresh` | — |
| POST | `/api/auth/logout` | — |
| GET | `/api/auth/me` | — |
| PATCH | `/api/auth/me` (pseudo) | — |
| GET | `/api/auth/.well-known/jwks.json` | Clé publique pour les autres services |

Scénario de connexion : [arc42 §6.3](../arc42/arc42-draft.md#63-authentification-connexion-google).
