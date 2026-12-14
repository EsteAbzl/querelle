[← Contrat d'API](README.md)

# realtime

> 🚧 **Brouillon**

Ne stocke rien : il garde les connexions WebSocket et pousse les événements aux clients. Il reçoit les événements publiés par [chat](chat.md) sur Redis Pub/Sub ([ADR-0006](../adr/0006-broker-pub-sub.md)) : abonnement au topic `server:{server_id}` dès qu'un de ses clients s'abonne à ce serveur, désabonnement quand le dernier part.

Traitement des événements reçus sur `server:{server_id}` ([ADR-0010](../adr/0010-verification-appartenance.md)) :

| Type | Traitement |
| --- | --- |
| `member.removed` | `{ "op": "unsubscribed", "reason": "removed" }` aux connexions du membre retiré, **puis** relais de l'événement aux autres connexions abonnées (mise à jour de la liste des membres) |
| `server.deleted` | `{ "op": "unsubscribed", "reason": "removed" }` à toutes les connexions abonnées à ce serveur ; pas de relais |
| Autres types | Relais `{ "op": "event", "type", "data" }` à toutes les connexions abonnées |

Au `subscribe`, la gateway s'abonne d'abord au topic Redis (confirmé), **puis** vérifie l'appartenance auprès de chat : un retrait publié pendant la vérification est forcément reçu, et annule le `subscribe` en cours.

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
// s'abonner à un serveur (appartenance vérifiée auprès de chat) ; idempotent
{ "op": "subscribe", "server_id": "..." }
// se désabonner d'un serveur (le front ne l'affiche plus, ou l'utilisateur l'a quitté) ; idempotent
{ "op": "unsubscribe", "server_id": "..." }
```

Avant un `auth` valide, tout autre message ferme la connexion (4001). Un `auth` accepté ne reçoit **pas de réponse** : un token refusé ferme la connexion, sinon le client peut envoyer ses `subscribe` aussitôt (ils sont traités dans l'ordre, après la vérification du token).

### Serveur → client

```jsonc
// abonnement confirmé : charger l'historique seulement après
{ "op": "subscribed", "server_id": "..." }
// désabonnement : à la demande du client ("requested"), ou membre exclu / parti / serveur supprimé ("removed")
{ "op": "unsubscribed", "server_id": "...", "reason": "requested" | "removed" }
// nouveau message (data = le message tel que renvoyé par l'API REST)
{ "op": "event", "type": "message.created",
  "data": { "id", "server_id", "channel_id", "author_id", "author_username", "content", "created_at" } }
// message supprimé
{ "op": "event", "type": "message.deleted", "data": { "id", "server_id", "channel_id" } }
// nouveau membre (le front l'ajoute à la liste des membres s'il l'a chargée, dédoublonnage par user_id)
{ "op": "event", "type": "member.added", "data": { "server_id", "user_id", "username", "role" } }
// membre parti ou exclu (reçu par les autres membres ; le membre retiré reçoit "unsubscribed")
{ "op": "event", "type": "member.removed", "data": { "server_id", "user_id" } }
// nouveau channel (le front l'ajoute à la liste, dédoublonnage par channel_id : l'admin qui l'a créé reçoit aussi la réponse 201)
{ "op": "event", "type": "channel.created", "data": { "server_id", "channel_id", "name", "created_at" } }
// channel renommé
{ "op": "event", "type": "channel.renamed", "data": { "server_id", "channel_id", "name" } }
// erreur sur une requête du client : la connexion reste ouverte
{ "op": "error", "code": "forbidden" | "unavailable" | "bad_request", "server_id": "..." }
```

| Code d'erreur | Cas | Réaction du front |
| --- | --- | --- |
| `forbidden` | `subscribe` sur un serveur dont l'utilisateur n'est pas membre | Ne plus afficher ce serveur. |
| `unavailable` | chat ne répond pas (la gateway n'a pas de cache, [ADR-0010](../adr/0010-verification-appartenance.md)) | Réessayer le `subscribe` plus tard (backoff). |
| `bad_request` | message illisible ou `op` inconnu | Bug côté front : journaliser. |

### Codes de fermeture

| Code | Cas | Réaction du front |
| --- | --- | --- |
| `4001` | Pas de `auth` valide dans les 5 s, token invalide, ou message envoyé avant `auth` | Obtenir un token (`/api/auth/refresh`), puis se reconnecter. |
| `4002` | Token expiré sans renouvellement | Idem. |
| `4003` | Connexion à Redis perdue ([ADR-0006](../adr/0006-broker-pub-sub.md)) | Se reconnecter (backoff) et rattraper l'historique. |
| `4004` | Token renvoyé pour un autre utilisateur (`sub` différent) | Se reconnecter avec le bon compte. |
| `1013` | auth injoignable : la gateway n'a encore jamais pu lire ses clés publiques et ne peut pas vérifier le token ; ou client trop lent : plus de 256 messages en attente d'envoi | Se reconnecter plus tard (backoff) et rattraper l'historique. |
| `1001` / `1006` | Arrêt ou redémarrage de la gateway, coupure réseau | Se reconnecter (backoff) et rattraper l'historique. |

La connexion est maintenue par les frames ping / pong du protocole WebSocket, envoyées par le serveur : rien à faire côté front.

Les événements publiés sur Redis ont la forme `{ "type", "version", "id", "occurred_at", "data", "request_id" }` ; la gateway transmet `type` et `data` au client (`request_id` ne sert qu'aux logs). L'ordre d'arrivée n'est pas garanti : le front trie les messages par `id` et dédoublonne par `id`.

Côté front (`frontend/src/api/realtime.ts`) : token renouvelé une minute avant son expiration (au plus un quart de sa durée de vie), et renvoyé sur la WebSocket à chaque renouvellement ; après 4001 / 4002, refresh puis reconnexion immédiate (avec backoff si cela se répète) ; sinon backoff exponentiel de 1 s à 30 s (±20 %), raccourci au retour du réseau ou quand l'onglet redevient visible. Chaque `subscribed` déclenche le rattrapage des données déjà chargées (channels, membres, messages `?after=`).

Scénario de connexion / reconnexion : [arc42 §6.2](../arc42/arc42-draft.md#62-connexion--reconnexion-websocket-et-rattrapage).
