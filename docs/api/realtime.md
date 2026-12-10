[← Contrat d'API](README.md)

# realtime

> 🚧 **Brouillon**

Ne stocke rien : il garde les connexions WebSocket et pousse les événements aux clients. Il reçoit les événements du service message par Redis Pub/Sub ([ADR-0006](../adr/0006-broker-pub-sub.md)) : abonnement au topic `server:{server_id}` dès qu'un de ses clients s'abonne à ce serveur, désabonnement quand le dernier part. Il s'abonne aussi au topic `community` : à la réception de `member.removed`, il désabonne aussitôt ce membre du serveur ([ADR-0010](../adr/0010-verification-appartenance.md)). Ce topic n'est jamais relayé aux clients.

| Méthode | Route | Remarque |
| --- | --- | --- |
| WS | `/ws` | — |

## Protocole WebSocket (`/ws`)

Messages JSON avec un champ `op`. Le client n'envoie que des messages de contrôle (`auth`, `subscribe`, `unsubscribe`) : aucun message métier (envoi, suppression…), qui passent par REST ([ADR-0005](../adr/0005-rest-ecriture-websocket-push.md)).

### Client → serveur

```jsonc
// 1er message obligatoire, dans les 5 s (sinon fermeture 4001)
{ "op": "auth", "token": "<access_token>" }
// renvoyé avec un token frais avant expiration (sinon fermeture 4002) ;
// le `sub` doit être le même (sinon fermeture 4004) ; l'appartenance de chaque abonnement est alors revérifiée
{ "op": "auth", "token": "<nouvel_access_token>" }
// s'abonner à un serveur (appartenance vérifiée auprès de community) ; idempotent
{ "op": "subscribe", "server_id": "..." }
// se désabonner d'un serveur (le front ne l'affiche plus, ou l'utilisateur l'a quitté) ; idempotent
{ "op": "unsubscribe", "server_id": "..." }
```

Avant un `auth` valide, tout autre message ferme la connexion (4001).

### Serveur → client

```jsonc
// abonnement confirmé : charger l'historique seulement après
{ "op": "subscribed", "server_id": "..." }
// désabonnement : à la demande du client ("requested"), ou membre exclu / parti ("removed")
{ "op": "unsubscribed", "server_id": "...", "reason": "requested" | "removed" }
// nouveau message (data = le message tel que renvoyé par l'API REST)
{ "op": "event", "type": "message.created",
  "data": { "id", "server_id", "channel_id", "author_id", "author_username", "content", "created_at" } }
// message supprimé
{ "op": "event", "type": "message.deleted", "data": { "id", "server_id", "channel_id" } }
// erreur sur une requête du client : la connexion reste ouverte
{ "op": "error", "code": "forbidden" | "unavailable" | "bad_request", "server_id": "..." }
```

| Code d'erreur | Cas | Réaction du front |
| --- | --- | --- |
| `forbidden` | `subscribe` sur un serveur dont l'utilisateur n'est pas membre | Ne plus afficher ce serveur. |
| `unavailable` | community ne répond pas (la gateway n'a pas de cache, [ADR-0010](../adr/0010-verification-appartenance.md)) | Réessayer le `subscribe` plus tard (backoff). |
| `bad_request` | message illisible ou `op` inconnu | Bug côté front : journaliser. |

### Codes de fermeture

| Code | Cas | Réaction du front |
| --- | --- | --- |
| `4001` | Pas de `auth` valide dans les 5 s, token invalide, ou message envoyé avant `auth` | Obtenir un token (`/api/auth/refresh`), puis se reconnecter. |
| `4002` | Token expiré sans renouvellement | Idem. |
| `4003` | Connexion à Redis perdue ([ADR-0006](../adr/0006-broker-pub-sub.md)) | Se reconnecter (backoff) et rattraper l'historique. |
| `4004` | Token renvoyé pour un autre utilisateur (`sub` différent) | Se reconnecter avec le bon compte. |
| `1001` / `1006` | Arrêt ou redémarrage de la gateway, coupure réseau | Se reconnecter (backoff) et rattraper l'historique. |

La connexion est maintenue par les frames ping / pong du protocole WebSocket, envoyées par le serveur : rien à faire côté front.

Les événements publiés sur Redis ont la forme `{ "type", "version", "id", "occurred_at", "data" }` ; la gateway transmet `type` et `data` au client. L'ordre d'arrivée n'est pas garanti : le front trie les messages par `id` et dédoublonne par `id`.

Scénario de connexion / reconnexion : [arc42 §6.2](../arc42/arc42-draft.md#62-connexion--reconnexion-websocket-et-rattrapage).
