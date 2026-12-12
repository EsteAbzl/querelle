[← Contrat d'API](README.md)

# chat

> 🚧 **Brouillon**

Serveurs, membres, rôles, invitations, channels **et** messages. Source de vérité des autorisations ([ADR-0012](../adr/0012-fusion-chat.md)).

L'appartenance (et, pour les routes d'un channel, le fait que le channel appartient bien au serveur) est vérifiée localement, dans la même transaction que l'opération : sinon 403 / 404. Le `server_id` est donné par l'URL ([ADR-0010](../adr/0010-verification-appartenance.md)).

## Événements publiés

Après chaque écriture (commit), chat publie sur le topic Redis `server:{server_id}` ([ADR-0006](../adr/0006-broker-pub-sub.md)). Un échec de publication ne fait pas échouer la requête.

| Type | Quand | `data` | Reçu par les clients |
| --- | --- | --- | --- |
| `message.created` | Envoi d'un message | le message tel que renvoyé par l'API | Oui |
| `message.deleted` | Suppression d'un message | `id`, `server_id`, `channel_id` | Oui |
| `channel.created` | Ajout d'un channel (rien pour `general`, créé avec le serveur) | `server_id`, `channel_id`, `name`, `created_at` | Oui |
| `channel.renamed` | Renommage d'un channel | `server_id`, `channel_id`, `name` | Oui |
| `member.added` | Un membre rejoint le serveur (pas pour un second `join`) | `server_id`, `user_id`, `username`, `role` | Oui |
| `member.removed` | Exclusion ou départ d'un membre | `server_id`, `user_id` | Oui pour les autres membres ; le membre retiré reçoit `unsubscribed` ([realtime](realtime.md)) |
| `server.deleted` | Départ de l'admin (suppression du serveur) | `server_id` | Non : tous les abonnés reçoivent `unsubscribed` |

## Serveurs, membres, invitations

| Méthode | Route | Remarque |
| --- | --- | --- |
| POST | `/api/servers` | `{name}` (1 à 50 caractères, espaces autour retirés). Le créateur devient l'unique `admin` du serveur (pas de nomination d'autres admins dans le MVP) ; un channel `general` est créé. 403 si le pseudo n'est pas encore choisi. Renvoie 201 `{id, name, role, created_at}` |
| GET | `/api/servers` (mes serveurs) | `[{id, name, role, created_at}]`, `role` étant celui de l'utilisateur. Met aussi à jour son pseudo copié dans ses appartenances |
| GET | `/api/servers/{id}/members` | `[{user_id, username, role, joined_at}]`, l'admin d'abord ; 403 si non-membre |
| DELETE | `/api/servers/{id}/members/me` | Quitter le serveur (SRV-04) ; publie `member.removed`. Si c'est l'admin, le serveur est supprimé (channels, invitations, appartenances **et messages**) et `server.deleted` est publié |
| POST | `/api/servers/{id}/invites` | Génère un code d'invitation (tout membre, SRV-07) : 8 caractères, utilisable autant de fois qu'on veut pendant 7 jours. Renvoie 201 `{code, server_id, expires_at}` ; 403 si non-membre |
| POST | `/api/invites/{code}/join` | Rejoindre un serveur avec un code ; publie `member.added`. Renvoie le serveur comme `GET /api/servers` : 201, ou 200 sans rien changer si déjà membre. 404 si le code est inconnu ou expiré, 403 si le pseudo n'est pas encore choisi |
| DELETE | `/api/servers/{id}/members/{user_id}` | Exclure un membre (MOD-01, admin) ; publie `member.removed` ; il peut revenir avec une nouvelle invitation. 400 si l'admin se vise lui-même, 404 si l'utilisateur n'est pas membre |

## Channels

| Méthode | Route | Remarque |
| --- | --- | --- |
| POST | `/api/servers/{id}/channels` | Ajouter un channel (CH-01, admin) ; publie `channel.created`. `{name}` : 1 à 30 caractères, espaces autour retirés, unique dans le serveur (409 sinon). Renvoie 201 `{id, server_id, name, created_at}` |
| GET | `/api/servers/{id}/channels` | `[{id, server_id, name, created_at}]`, du plus ancien (`general`) au plus récent ; 403 si non-membre |
| PATCH | `/api/channels/{id}` | Renommer un channel (CH-02, admin) ; publie `channel.renamed` (rien si le nom ne change pas). `{name}` : mêmes règles qu'à la création. 404 si le channel n'existe pas |

## Messages

| Méthode | Route | Remarque |
| --- | --- | --- |
| POST | `/api/servers/{sid}/channels/{id}/messages` | Publie `message.created`. `{content}` : 1 à 2000 caractères, espaces autour retirés. Renvoie 201 `{id, server_id, channel_id, author_id, author_username, content, created_at}` ; 403 si non-membre, 404 si le channel n'est pas dans ce serveur |
| GET | `/api/servers/{sid}/channels/{id}/messages ?before={msg_id} \| ?after={msg_id} &limit=50` | requis par le rattrapage [§6.2](../arc42/arc42-draft.md#62-connexion--reconnexion-websocket-et-rattrapage). Une page toujours du plus ancien au plus récent : sans paramètre, les derniers messages ; `before`, ceux juste avant ; `after`, ceux juste après. `limit` de 1 à 100. `before` et `after` ensemble : 422. Les messages supprimés n'apparaissent pas |
| DELETE | `/api/messages/{id}` | Auteur du message (MSG-05) ou `admin` du serveur (MOD-04) ; publie `message.deleted`. Suppression logique : le texte est effacé. 404 si le message n'existe pas ou est déjà supprimé |

## Route interne (appelée par realtime)

| Méthode | Route | Remarque |
| --- | --- | --- |
| GET | `/internal/servers/{id}/members/{user_id}` `?channel_id={channel_id}` | Appartenance + rôle (`admin` ou `user`) ; 403 si non-membre. Avec `channel_id`, vérifie aussi que le channel appartient au serveur (404 sinon) |
