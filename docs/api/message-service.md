[← Contrat d'API](README.md)

# message-service

> 🚧 **Brouillon**

> ⚠️ Incohérences non tranchées (channel → serveur) — voir [arc42 §11.2](../arc42/arc42-draft.md#112-points-ouverts).

Écriture, stockage, historique des messages.

| Méthode | Route | Remarque |
| --- | --- | --- |
| POST | `/api/channels/{id}/messages` ⟷ `/api/servers/{sid}/channels/{id}/messages` | — |
| GET | `/api/channels/{id}/messages ?before={msg_id} \| ?after={msg_id} &limit=50` | requis par le rattrapage [§6.2](../arc42/arc42-draft.md#62-connexion--reconnexion-websocket-et-rattrapage) |
| DELETE | `/api/messages/{id}` | — |

