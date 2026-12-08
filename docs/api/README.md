[← Documentation](../README.md)

# Contrat d'API (contrat initial pour le front)

> 🚧 **Brouillon**

Extrait de l'arc42, [§5 Vue en briques](../arc42/arc42-draft.md#5-vue-en-briques-containers).

Toutes les routes exigent l'en-tête `Authorization: Bearer <access_token>`, sauf les routes de connexion (`/api/auth/google/*` *(option : Google)*, `/api/auth/refresh`) et la clé publique (`jwks.json`).

Les routes `/internal/*` ne sont accessibles que sur le réseau Docker interne, jamais depuis le navigateur.

| Service | Responsabilité |
| --- | --- |
| [auth-service](auth-service.md) | Connexion (Google ⟷ pseudo + mot de passe), comptes et jetons. Ne connaît rien des serveurs. |
| [community-service](community-service.md) | Serveurs, membres, rôles, invitations, channels. Source de vérité des autorisations. |
| [message-service](message-service.md) | Écriture, stockage, historique des messages. |
| [realtime-gateway](realtime-gateway.md) | Ne stocke rien : garde les connexions WebSocket et pousse les événements aux clients. Inclut le protocole WebSocket. |
