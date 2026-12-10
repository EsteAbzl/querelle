[← Contrat d'API](README.md)

# community

> 🚧 **Brouillon**

Serveurs, membres, rôles, invitations, channels. Source de vérité des autorisations. Après chaque retrait de membre (exclusion, départ, suppression du serveur), publie `member.removed` (`data` : `server_id`, `user_id`) sur le topic Redis `community` ([ADR-0010](../adr/0010-verification-appartenance.md)).

| Méthode | Route | Remarque |
| --- | --- | --- |
| POST | `/api/servers` | Le créateur devient l'unique `admin` du serveur (pas de nomination d'autres admins dans le MVP) |
| GET | `/api/servers` (mes serveurs) | — |
| GET | `/api/servers/{id}/members` | — |
| DELETE | `/api/servers/{id}/members/me` | Quitter le serveur (SRV-04). Si c'est l'admin, le serveur est supprimé (channels, invitations, appartenances) et `member.removed` est publié pour chaque membre |
| POST | `/api/servers/{id}/invites` | Génère un code d'invitation |
| POST | `/api/invites/{code}/join` | Rejoindre un serveur avec un code |
| POST | `/api/servers/{id}/channels` | Ajouter un channel (CH-01, admin) |
| GET | `/api/servers/{id}/channels` | — |
| PATCH | `/api/channels/{id}` | Renommer un channel (CH-02, admin) |
| DELETE | `/api/servers/{id}/members/{user_id}` | Exclure un membre (MOD-01, admin) ; il peut revenir avec une nouvelle invitation |
| GET | `/internal/servers/{id}/members/{user_id}` `?channel_id={channel_id}` | Interne : appartenance + rôle (`admin` ou `user`). Avec `channel_id`, vérifie aussi que le channel appartient au serveur (404 sinon) |
