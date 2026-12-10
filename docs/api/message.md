[← Contrat d'API](README.md)

# message

> 🚧 **Brouillon**

Écriture, stockage, historique des messages. Le `server_id` est donné par l'URL : message vérifie l'appartenance **et** que le channel appartient bien à ce serveur en un seul appel à `GET /internal/servers/{sid}/members/{user_id}?channel_id={id}` (cache 30 s, vidé pour un membre à la réception de `member.removed` sur le topic Redis `community`, [ADR-0010](../adr/0010-verification-appartenance.md)) ; sinon 403 / 404. Après chaque écriture (commit), publie `message.created` / `message.deleted` sur le topic Redis `server:{server_id}` ([ADR-0006](../adr/0006-broker-pub-sub.md)).

| Méthode | Route | Remarque |
| --- | --- | --- |
| POST | `/api/servers/{sid}/channels/{id}/messages` | — |
| GET | `/api/servers/{sid}/channels/{id}/messages ?before={msg_id} \| ?after={msg_id} &limit=50` | requis par le rattrapage [§6.2](../arc42/arc42-draft.md#62-connexion--reconnexion-websocket-et-rattrapage) |
| DELETE | `/api/messages/{id}` | Auteur du message (MSG-05) ou `admin` du serveur (MOD-04) |

