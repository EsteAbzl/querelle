[← Documentation](../README.md)

# Contrat d'API (contrat initial pour le front)

> 🚧 **Brouillon**

Extrait de l'arc42, [§5 Vue en briques](../arc42/arc42-draft.md#5-vue-en-briques-containers).

Toutes les routes exigent l'en-tête `Authorization: Bearer <access_token>`, sauf :

- les routes de connexion et de session, qui utilisent le cookie de refresh : `/api/auth/google/*`, `/api/auth/demo/login`, `/api/auth/refresh`, `/api/auth/logout` ;
- la clé publique (`jwks.json`) et `/health` ;
- la WebSocket `/ws`, où le token est envoyé dans le premier message `auth` (un navigateur ne peut pas ajouter d'en-tête à une WebSocket) ;
- les routes `/internal/*`, appelées entre services sur le réseau Docker interne.

Le refresh token circule uniquement dans un cookie `HttpOnly; Secure; SameSite=Strict; Path=/api/auth` ([ADR-0008](../adr/0008-authentification-jwt.md)).

Les routes `/internal/*` ne sont accessibles que sur le réseau Docker interne, jamais depuis le navigateur.

| Service | Responsabilité |
| --- | --- |
| [auth](auth.md) | Connexion Google, comptes et jetons. Ne connaît rien des serveurs. |
| [community](community.md) | Serveurs, membres, rôles, invitations, channels. Source de vérité des autorisations. |
| [message](message.md) | Écriture, stockage, historique des messages. |
| [realtime](realtime.md) | Ne stocke rien : garde les connexions WebSocket et pousse les événements aux clients. Inclut le protocole WebSocket. |
