# ADR-0007 — PostgreSQL, une base par service

- **Statut** : Proposée  
- **Date** : 2026-12-09

## Contexte

Les données d'auth et de community sont relationnelles, faiblement volumineuses, et exigent des contraintes fortes (pseudo unique, appartenance unique). Les messages sont un flux quasi en ajout seul (suppression logique), très volumineux, lu par channel et par ordre chronologique.

## Décision

- PostgreSQL pour les 3 services avec état (realtime n'a pas de base). Chaque service a sa propre base et ses propres identifiants de connexion, et personne d'autre n'y accède. Chaque service gère son schéma avec ses migrations Alembic (ADR-0004).  
- MVP : une seule instance PostgreSQL hébergeant 3 bases (`auth_db`, `community_db`, `message_db`) pour simplifier le `docker compose`. La séparation logique permet de passer à 3 instances sans changer de code.  
- Index principal des messages : `(channel_id, id DESC)`. Les identifiants sont des UUIDv7, donc triés par date : l'index couvre l'historique paginé, et le front peut trier les messages par `id` comme le demande ADR-0006. Ils sont générés par PostgreSQL (`DEFAULT uuidv7()`, disponible depuis **PostgreSQL 18**, version fixée dans le `docker compose`). Deux messages créés dans la même milliseconde peuvent être mal ordonnés : négligeable.  
- message copie le pseudo de l'auteur, connu au moment de l'écriture, dans chaque message (`author_username`) : pas d'appel à auth pour afficher l'historique. Cela tranche l'option laissée ouverte par ADR-0003.

## Alternatives

- **Une base partagée** : plus simple (jointures), mais couple les services par le schéma — anti-pattern microservices.  
- **Un schéma par service dans une seule base** : encore plus léger, mais l'isolation repose sur les droits et le passage à plusieurs instances demande une migration.  
- **MongoDB pour les messages** : schéma souple, mais aucun besoin réel ici ; perte des garanties transactionnelles pour peu de gain.  
- **Cassandra / ScyllaDB pour les messages** : le bon choix à très grande échelle (écritures massives, partitionnement par channel — c'est le chemin suivi par Discord), mais complexe à opérer. **Documenté comme évolution** (arc42 §8.4).

## Conséquences

- (+) Une seule techno de base à maîtriser ; contraintes d'intégrité locales.  
- (−) Pas de clé étrangère entre services : cohérence assurée applicativement. Ex. : à la suppression d'un serveur (départ de son admin, ou SRV-02 en bonus), message doit purger les messages. Cela demande un événement fiable, que Redis Pub/Sub ne garantit pas (ADR-0006) : la purge attend l'introduction d'événements durables ; d'ici là, les messages d'un serveur supprimé restent en base mais ne sont plus accessibles (l'appartenance est refusée).  
- (−) Une instance unique \= SPOF en MVP ; cible : primaire \+ répliques par service.
