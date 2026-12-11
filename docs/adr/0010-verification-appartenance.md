# ADR-0010 — Vérification d'appartenance par realtime : route interne, événement `member.removed`

- **Statut** : Proposée  
- **Date** : 2026-12-09  
- **Amendée** : 2026-12-11 (ADR-0012 : message est fusionné dans chat ; plus de cache ; révocation sur `server:{server_id}`)

## Contexte

chat est la source de vérité des appartenances (ADR-0012) ; les rôles ne sont pas dans le JWT (ADR-0008). Dans chat, l'appartenance est vérifiée par une requête SQL locale, dans la même transaction que l'écriture. realtime, service séparé, doit la vérifier à chaque `subscribe`. Deux contraintes :

- chat a besoin du `server_id` pour publier sur `server:{server_id}` (ADR-0006) et pour vérifier qu'un channel appartient au serveur.
- Un membre exclu ou parti doit cesser de recevoir les messages sans attendre, alors que la revérification à chaque authentification sur la WebSocket (ADR-0006) n'a lieu que toutes les 15 min au plus (ADR-0008).

## Décision

- **`server_id` dans l'URL** : `/api/servers/{sid}/channels/{id}/messages`. `DELETE /api/messages/{id}` utilise le `server_id` stocké dans le message (modèle de données, [arc42 §5.2](../arc42/arc42-draft.md#52-modèle-de-données-mvp)).
- **Une route interne** dans chat, appelée par realtime : `GET /internal/servers/{sid}/members/{user_id}?channel_id={id}` renvoie le rôle ; 403 si non-membre, 404 si le channel n'appartient pas au serveur.
- realtime **n'a pas de cache** : il appelle chat (timeout 2 s) au `subscribe` et à chaque nouvelle authentification sur la WebSocket ; si chat ne répond pas, le `subscribe` est refusé (`unavailable`).
- **Révocation sur le topic du serveur** : après chaque retrait, chat publie sur `server:{server_id}` (ADR-0006) `member.removed` `{server_id, user_id}` (exclusion ou départ) ou un seul `server.deleted` `{server_id}` (suppression du serveur par le départ de son admin). realtime désabonne aussitôt le ou les membres concernés (`{ "op": "unsubscribed", "server_id", "reason": "removed" }`). Cela ramène le délai de 15 min à quelques millisecondes.
- **Ordre au `subscribe`** : realtime s'abonne au topic Redis du serveur (confirmé) **avant** d'appeler la route interne. Un `member.removed` reçu pendant la vérification annule le `subscribe` en cours.
- **Filet de sécurité** si l'événement est perdu : la revérification à chaque authentification sur la WebSocket (ADR-0006) reste en place.

## Alternatives

- **Topic dédié `membership`** (version initiale) : abonnement global de toutes les instances, révocations non ordonnées avec les messages ; utile seulement quand un service séparé (message) devait aussi vider un cache.  
- **Topic par utilisateur `user:{user_id}`** : ciblé et extensible (serveur rejoint dans un autre onglet, déconnexion, notifications), mais un abonnement par utilisateur connecté et un ordre d'abonnement délicat. Évolution possible.  
- **Route interne channel → serveur** : URL plus courtes, mais deux appels au lieu d'un.  
- **Cache dans realtime** : inutile, ses appels sont rares (un par `subscribe`, puis un par abonnement toutes les 15 min au plus).  
- **Pas d'événement (délai de 15 min accepté)** : rien à coder, mais un membre exclu continue de recevoir les messages.

## Conséquences

- (+) Un seul appel interne par `subscribe` ; un membre retiré cesse de recevoir les messages dès la réception de l'événement.  
- (+) Aucune nouvelle techno ni nouveau topic (Redis, ADR-0006) ; fonctionne avec plusieurs instances.  
- (−) Pendant une panne de chat, les nouveaux `subscribe` sont refusés ; les abonnements existants continuent.  
- (−) Si l'événement est perdu, le délai redevient au plus 15 min (temps réel) — accepté. L'écriture et l'historique, vérifiés localement par chat, sont refusés immédiatement dans tous les cas.
