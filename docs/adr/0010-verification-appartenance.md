# ADR-0010 — Vérification d'appartenance entre services : route interne, cache 30 s, événement `member.removed`

- **Statut** : Proposée  
- **Date** : 2026-12-09

## Contexte

community est la source de vérité des appartenances (ADR-0003) ; les rôles ne sont pas dans le JWT (ADR-0008). message doit vérifier l'appartenance à chaque requête, et realtime à chaque `subscribe`. Trois contraintes :

- message a besoin du `server_id` pour vérifier l'appartenance et publier sur `server:{server_id}` (ADR-0006) ; un channel seul ne le donne pas.
- Appeler community à chaque requête le met sur le chemin critique (ADR-0003 prévoit « cache + timeouts »).
- Un membre exclu ou parti doit perdre l'accès sans attendre, alors qu'ADR-0006 accepte qu'il reçoive encore les messages en temps réel jusqu'à sa prochaine authentification sur la WebSocket, soit jusqu'à 15 min avec ADR-0008.

## Décision

- **`server_id` dans l'URL** : `/api/servers/{sid}/channels/{id}/messages`. `DELETE /api/messages/{id}` utilise le `server_id` stocké dans le message (modèle de données, [arc42 §5.2](../arc42/arc42-draft.md#52-modèle-de-données-mvp)).
- **Une route interne** : `GET /internal/servers/{sid}/members/{user_id}?channel_id={id}` renvoie le rôle ; 403 si non-membre, 404 si le channel n'appartient pas au serveur (sinon un membre du serveur A pourrait écrire dans un channel du serveur B).
- **Appel HTTP**, timeout 2 s. message garde un **cache de 30 s** des réponses positives ; si l'entrée a expiré et que community ne répond pas : **refus** (503).
- realtime n'a **pas de cache** : il n'appelle community qu'au `subscribe` et à chaque nouvelle authentification sur la WebSocket ; si community ne répond pas, le `subscribe` est refusé (`unavailable`).
- **`member.removed`** : après chaque retrait d'un membre, community publie `{server_id, user_id}` sur un nouveau topic Redis **`community`** (format d'ADR-0006, jamais relayé aux clients). message vide l'entrée de son cache ; realtime désabonne aussitôt le membre (`{ "op": "unsubscribed", "server_id", "reason": "removed" }`). Cela ramène ce délai de 15 min à quelques millisecondes.
- **Filets de sécurité** si l'événement est perdu : l'entrée expire au plus 30 s plus tard ; message vide son cache s'il perd Redis ; la revérification à chaque authentification sur la WebSocket (ADR-0006) reste en place.

## Alternatives

- **Route interne channel → serveur** : URL plus courtes, mais deux appels au lieu d'un.  
- **Copie locale des appartenances** par événements : plus d'appel synchrone, mais demande des événements durables (évolution prévue par ADR-0006).  
- **Cache aussi dans realtime** : inutile, ses appels sont rares (un par `subscribe`, puis un par abonnement toutes les 15 min au plus).  
- **Servir l'entrée expirée pendant une panne** : 0 erreur, mais autorise à partir d'une information périmée.  
- **Pas d'événement (délai de 30 s et 15 min accepté)** : rien à coder, mais un membre exclu garde l'accès.

## Conséquences

- (+) Un seul appel interne par requête non mise en cache ; un membre retiré perd l'accès dès la réception de l'événement.  
- (+) Aucune nouvelle techno (Redis, ADR-0006) ; fonctionne avec plusieurs instances.  
- (−) Pendant une panne de community, les écritures échouent (503) au plus 30 s après son début — accepté.  
- (−) Si `member.removed` est perdu, le délai redevient au plus 30 s (envoi) et 15 min (temps réel) — accepté.
