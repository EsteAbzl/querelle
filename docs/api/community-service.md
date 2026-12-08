[← Contrat d'API](README.md)

# community-service

> 🚧 **Brouillon**

> ⚠️ Incohérences non tranchées (invitations, channel → serveur) — voir [arc42 §11.2](../arc42/arc42-draft.md#112-points-ouverts).

Serveurs, membres, rôles, invitations, channels. Source de vérité des autorisations.

| Méthode | Route | Remarque |
| --- | --- | --- |
| POST | `/api/servers` | tag, bonus |
| GET | `/api/servers` (mes serveurs) | — |
| GET | `/api/servers/{id}/members` | — |
| DELETE | `/api/servers/{id}/members/me` | — |
| POST | `/api/servers/{id}/invites` | Bonus ⟷ MVP |
| POST | `/api/invites/{code}/join` | — |
| POST | `/api/servers/{id}/channels` | — |
| GET | `/api/servers/{id}/channels` | — |
| PATCH | `/api/channels/{id}` | — |
| DELETE | `/api/servers/{id}/members/{user_id}` | — |
| GET | `/internal/servers/{id}/members/{user_id}` | Interne : appartenance + rôle |
| GET | `/internal/channels/{id}` ⟷ ??? | Interne : serveur d'un channel (route interne ⟷ server_id dans l'URL ⟷ copie locale) |
