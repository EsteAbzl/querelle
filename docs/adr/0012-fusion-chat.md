# ADR-0012 — Fusion de community et message en un service chat

- **Statut** : Acceptée  
- **Date** : 2026-12-11  
- **Remplace** : [ADR-0003](0003-decoupage-services.md)

## Contexte

ADR-0003 séparait community (serveurs, membres, channels) et message (écriture, historique). À l'usage de la conception :

- Toute opération sur un message (écrire, lire l'historique, supprimer) demande l'appartenance et le rôle de l'utilisateur, détenus par community.
- Séparés, message dépend de community de façon synchrone : route interne, cache de 30 s, invalidation par événement, refus 503 quand community ne répond pas. L'écriture tombe environ 30 s après community : l'isolation des pannes attendue de la séparation est faible.
- La purge des messages d'un serveur supprimé demande des événements durables, absents du MVP (ADR-0006, ADR-0007) : les messages resteraient orphelins.
- La séparation ne paie vraiment qu'avec une copie locale des appartenances alimentée par des événements durables, hors de portée pour la remise du 15 décembre.

## Décision

- **3 services** : auth, **chat** (serveurs, membres, rôles, invitations, channels **et** messages), realtime.
- **Une base `chat_db`** avec de vraies clés étrangères : un message référence le couple `(channel_id, server_id)` de son channel, et tout est supprimé en cascade depuis le serveur (ADR-0007).
- **Deux modules dans chat**, `community` et `messages`. `messages` ne lit les appartenances que par une seule fonction, `membership.get_role(server_id, user_id, channel_id)`, et n'importe rien de `community`. C'est la frontière qui permettra de ressortir `messages` en service si son volume l'exige.
- **realtime reste séparé** (scalabilité des connexions) : il vérifie l'appartenance par la route interne de chat, et reçoit les révocations sur `server:{server_id}` (ADR-0006, ADR-0010).
- Le contrat d'API public ne change pas.

## Alternatives

- **Garder 4 services avec un cache de 30 s** (ADR-0003 + version initiale d'ADR-0010) : montre la séparation, mais au prix d'un cache, d'une invalidation et d'un 503, pour une isolation faible.
- **Garder 4 services avec un cache long révocable** (15 min, compteur de génération, outbox côté community) : vraie isolation, mais plus de code et des cas de perte d'événement à couvrir.
- **Copie locale des appartenances dans message**, alimentée par des événements durables : la bonne cible (arc42 §8.4), mais demande NATS ou Kafka.
- **Fusion sans frontière interne** : plus simple, mais re-séparer demanderait de tout démêler.
- **Fusionner aussi realtime** : déjà écartée par ADR-0003 (on ne pourrait plus scaler les connexions indépendamment des écritures).

## Conséquences

- (+) Plus d'appel synchrone sur le chemin d'écriture ; un membre exclu perd immédiatement l'accès en écriture et à l'historique.
- (+) Intégrité garantie par la base ; plus de messages orphelins ; moins de code et de configuration.
- (−) Serveurs et messages scalent ensemble ; une surcharge des messages ralentit aussi la route interne appelée par realtime.
- (−) Changer le stockage des messages (Cassandra / ScyllaDB, arc42 §8.4) imposera d'abord de ressortir le module `messages`.
- (−) Supprimer un gros serveur est une grosse transaction ; en cible : suppression logique puis purge en tâche de fond.
- (−) Un seul scope de commit (`feat(chat)`) au lieu de deux : chacun indique le module dans le message de commit.
