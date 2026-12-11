# ADR-0006 — Redis Pub/Sub pour la diffusion temps réel entre instances

- **Statut** : Acceptée
- **Date** : 2026-12-09
- **Amendée** : 2026-12-11 (ADR-0012 : chat publie tous les événements ; révocations sur le topic du serveur)

## Contexte

Avec plusieurs instances de realtime, l'émetteur et le destinataire d'un message sont rarement connectés à la même instance. chat doit donc publier chaque événement de façon à ce que toutes les instances concernées le reçoivent. Pas besoin de persistance et de replay des événements car la source de vérité est dans la base de chat.

## Décision

- chat publie les événements sur **Redis Pub/Sub** (un conteneur `redis` non exposé, dès le MVP), un topic par serveur **`server:{server_id}`**, **après le commit** en base. Un échec de publication est journalisé et ne fait pas échouer la requête.
- Événements publiés :

| Type | Quand | Traitement par realtime |
| :---- | :---- | :---- |
| `message.created`, `message.deleted` | Envoi, suppression d'un message | Relayé aux clients |
| `channel.created`, `channel.renamed` | Ajout, renommage d'un channel (rien pour le channel `general` créé avec le serveur) | Relayé : sans lui, les autres membres recevraient des messages d'un channel inconnu de leur front |
| `member.added` | Un membre rejoint le serveur | Relayé (liste des membres). Ne sert pas aux autorisations : les refus ne sont jamais mis en cache |
| `member.removed` | Exclusion ou départ d'un membre | `{ "op": "unsubscribed", "reason": "removed" }` aux connexions de ce membre, **et** relayé aux autres (liste des membres) |
| `server.deleted` | Départ de l'admin (suppression du serveur) | `unsubscribed` (`removed`) pour toutes les connexions abonnées à ce serveur ; non relayé |

- **MVP : une seule instance de realtime** (arc42 §7.1). Redis est malgré tout utilisé dès le MVP, pour que l'ajout d'instances en cible ne demande aucun changement de code.
- Chaque instance realtime s'abonne aux topics des serveurs auxquels au moins un de ses clients est abonné, et relaie localement. Au `subscribe` d'un client, elle s'abonne d'abord au topic Redis (confirmé), **puis** vérifie l'appartenance (ADR-0010) : une révocation publiée pendant la vérification est forcément reçue.
- **Pas de perte silencieuse** : si une instance de realtime perd sa connexion à Redis, elle ferme les WebSockets de ses clients, qui se reconnectent et rattrapent l'historique par REST.
- **Ordre côté client** : `subscribe` → accusé de réception → chargement de l'historique → dédoublonnage par `id`, pour ne rien perdre entre l'historique et le flux.
- **Membre exclu ou parti** : en plus de `member.removed`, la gateway revérifie l'appartenance de chaque abonnement à chaque nouvelle authentification du client sur la WebSocket (ADR-0005) et désabonne le client s'il n'est plus membre (filet de sécurité si l'événement est perdu).
- Format d'événement versionné : `{ "type", "version", "id", "occurred_at", "data" }`. Les événements relayés le sont sous la forme `{ "op": "event", "type", "data" }` ; `data` contient toujours `server_id`, et `channel_id` pour les événements de message et de channel. L'ordre d'arrivée n'est pas garanti : le front trie par `id` de message, qui doit donc être triable dans le temps.

## Alternatives

| Option | Pour | Contre |
| :---- | :---- | :---- |
| **Redis Pub/Sub** (retenu) | Très simple, latence minimale, une seule techno légère. | At-most-once : un abonné déconnecté perd les événements ; pas de rejeu. |
| Redis Streams | Persistance, groupes de consommateurs. | Plus complexe ; inutile pour du fan-out éphémère. |
| NATS (JetStream) | Conçu pour ce cas, léger, durable si besoin. | Une techno de plus à apprendre. |
| Kafka | Durable, rejouable, standard pour l'event sourcing. | Lourd à opérer, surdimensionné pour le MVP. |

## Conséquences

- (+) Mise en œuvre en quelques dizaines de lignes ; un seul type de topic pour les messages et les révocations, qui arrivent ainsi dans l'ordre de publication et seulement aux instances concernées.
- (−) Perte possible d'événements → **compensée par le rattrapage REST** à la reconnexion (la base reste la source de vérité).
- (−) Si `member.removed` est perdu, un membre exclu peut encore recevoir les messages en temps réel jusqu'à sa prochaine authentification sur la WebSocket (15 min au plus) — accepté.
- **Évolution prévue** : quand d'autres consommateurs apparaîtront (mentions/notifications, classement), il faudra des événements **durables** → introduire NATS JetStream ou Kafka (nouvelle ADR). Redis Pub/Sub peut rester pour le fan-out éphémère. Un topic par utilisateur (`user:{user_id}`) permettrait aussi de synchroniser les onglets d'un même utilisateur (serveur rejoint, déconnexion).
