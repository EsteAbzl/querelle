# ADR-0007 — PostgreSQL, une base par service

- **Statut** : Acceptée  
- **Date** : 2026-12-09  
- **Amendée** : 2026-12-11 (ADR-0012 : `chat_db` remplace `community_db` et `message_db`)

## Contexte

Les données d'auth et de chat (serveurs, membres, channels) sont relationnelles, faiblement volumineuses, et exigent des contraintes fortes (pseudo unique, appartenance unique). Les messages sont un flux quasi en ajout seul (suppression logique), très volumineux, lu par channel et par ordre chronologique.

## Décision

- PostgreSQL pour les 2 services avec état (realtime n'a pas de base). Chaque service a sa propre base et ses propres identifiants de connexion, et personne d'autre n'y accède. Chaque service gère son schéma avec ses migrations Alembic (ADR-0004).  
- MVP : une seule instance PostgreSQL hébergeant 2 bases (`auth_db`, `chat_db`) pour simplifier le `docker compose`. La séparation logique permet de passer à 2 instances sans changer de code.  
- Dans `chat_db`, les clés étrangères sont réelles : un message référence le couple `(channel_id, server_id)` de son channel (la base garantit qu'un message est dans un channel de son serveur), et tout est supprimé en cascade depuis le serveur (appartenances, invitations, channels, messages).  
- Index principal des messages : `(channel_id, id DESC)`. Les identifiants sont des UUIDv7, donc triés par date : l'index couvre l'historique paginé, et le front peut trier les messages par `id` comme le demande ADR-0006. Ils sont générés par PostgreSQL (`DEFAULT uuidv7()`, disponible depuis **PostgreSQL 18**, version fixée dans le `docker compose`). Deux messages créés dans la même milliseconde peuvent être mal ordonnés : négligeable.  
- chat copie le pseudo, connu par le JWT, là où il l'affiche : dans chaque message (`author_username`, au moment de l'écriture) et dans chaque appartenance (`memberships.username`, à l'adhésion puis à chaque chargement de ses serveurs par l'utilisateur). Pas d'appel à auth pour afficher l'historique ou la liste des membres. Un pseudo modifié n'est pas répercuté sur les messages déjà écrits.

## Alternatives

- **Une base partagée** : plus simple (jointures), mais couple les services par le schéma — anti-pattern microservices.  
- **Un schéma par service dans une seule base** : encore plus léger, mais l'isolation repose sur les droits et le passage à plusieurs instances demande une migration.  
- **MongoDB pour les messages** : schéma souple, mais aucun besoin réel ici ; perte des garanties transactionnelles pour peu de gain.  
- **Cassandra / ScyllaDB pour les messages** : le bon choix à très grande échelle (écritures massives, partitionnement par channel — c'est le chemin suivi par Discord), mais complexe à opérer. **Documenté comme évolution** (arc42 §8.4) : il faudra d'abord ressortir le module `messages` de chat (ADR-0012).

## Conséquences

- (+) Une seule techno de base à maîtriser ; contraintes d'intégrité locales.  
- (+) Supprimer un serveur supprime ses messages dans la même transaction : pas de messages orphelins.  
- (−) Pas de clé étrangère entre `auth_db` et `chat_db` : `user_id` et `author_id` sont des références logiques.  
- (−) Supprimer un gros serveur est une grosse transaction ; en cible : suppression logique puis purge en tâche de fond.  
- (−) Une instance unique \= SPOF en MVP ; cible : primaire \+ répliques par service.
