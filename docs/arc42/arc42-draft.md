[← Documentation](../README.md)

![Logo CY Tech](../images/logo-cytech.png)

# Documentation d'architecture (arc42) — Querelle

Projet Architecture Microservice : Querelle

ABEHZELE Esteban · CAPBLANCQ Sylvain · CAZET-SUPERVIELLE Raphaël · CHOSSON Clément — Année 2026-2027

> 🚧 **Brouillon**

## Table des matières

🚧 = brouillon

1. [Introduction et objectifs](#1-introduction-et-objectifs)
2. [Contraintes](#2-contraintes)
3. [Contexte et périmètre](#3-contexte-et-périmètre) 🚧
4. [Stratégie de solution](#4-stratégie-de-solution) 🚧
5. [Vue en briques (containers)](#5-vue-en-briques-containers) 🚧 — contrat d'API : [docs/api](../api/README.md) 🚧
6. [Vue d'exécution (scénarios clés)](#6-vue-dexécution-scénarios-clés) 🚧
7. [Vue de déploiement](#7-vue-de-déploiement) 🚧
8. [Concepts transverses](#8-concepts-transverses) 🚧
9. [Décisions d'architecture](#9-décisions-darchitecture)
10. [Exigences de qualité — scénarios](#10-exigences-de-qualité--scénarios)
11. [Risques et dette technique](#11-risques-et-dette-technique) — dont [points ouverts](#112-points-ouverts)
12. [Glossaire](#12-glossaire)


---

# 1. Introduction et objectifs

> ⚠️ Incohérences non tranchées (Q2 et bus d'événements) — voir [arc42 §11.2](#112-points-ouverts).

## 1.1. Le produit

Querelle est une messagerie communautaire (type Discord) pour supporters « ultras » / hooligans : les utilisateurs se regroupent en serveurs (crews), discutent dans des channels en temps réel, et (à terme) organisent des rendez-vous entre serveurs. La connexion se fait avec un compte Google ⟷ un pseudo + mot de passe.

## 1.2. Objectifs de qualité (top 4, par priorité)

| # | Objectif | Scénario concret |
| --- | --- | --- |
| Q1 | Temps réel | Un message envoyé apparaît chez les autres membres connectés du channel en < 500 ms. |
| Q2 | Scalabilité horizontale | Si le nombre d'utilisateurs est multiplié par 10, on ajoute des instances sans modifier le code ⟷ en remplaçant la diffusion par un bus. |
| Q3 | Disponibilité | Le redémarrage du service temps réel ne fait perdre aucun message : les clients se reconnectent et rattrapent l'historique. |
| Q4 | Exploitabilité | Un exploitant voit si un service est vivant (/health) et retrouve une erreur dans les logs grâce à son request_id. |

## 1.3. Parties prenantes

| Rôle | Attente |
| --- | --- |
| Membres / admins de serveur | Discuter en temps réel, gérer leur serveur. |
| Exploitant (admin système) | Observer, déployer, diagnostiquer. |
| Équipe de reprise | Comprendre ce qui est fait et ce qui est seulement conçu. |


---

# 2. Contraintes

| Type | Contrainte |
| --- | --- |
| Organisation | 4 personnes (2 ICC front + back, 2 IA back), rendu le 15/12/2026 à 20 h, oral le 16/12/2026. |
| Organisation | Git obligatoire, Conventional Commits, notes individuelles basées sur les commits. |
| Technique | Front en Lit / React / Vue / Angular (ICC). Back en Python / FastAPI (choix d'équipe, ADR-0004). |
| Technique | Le projet doit pouvoir être lancé par une personne extérieure avec la seule documentation → docker compose up. |
| Conventions | Monorepo (ADR-0002), ADR au format MADR simplifié. |


---

# 3. Contexte et périmètre

> 🚧 **Brouillon**

> ⚠️ Incohérences non tranchées (mode de connexion, HTTPS / WSS, événement de suppression, invitations, specs des fonctionnalités conçues) — voir [arc42 §11.2](#112-points-ouverts).

## 3.1. Contexte métier

```mermaid
flowchart LR
    membre(["Membre / Admin de serveur"])
    exploitant(["Exploitant"])
    querelle["Querelle"]
    google["Google"]

    membre -- "HTTPS ⟷ HTTP (REST) + WSS ⟷ WS" --> querelle
    exploitant -- "Logs, /health" --> querelle
    querelle -- "Connexion OAuth 2.0 (option Google)" --> google
```

*Figure 1 — Contexte métier*

Système externe : Google, pour la connexion (OAuth 2.0 / OpenID Connect) ⟷ aucun (pseudo + mot de passe gérés par auth-service).

## 3.2. Contexte technique

| Canal | Protocole | Usage |
| --- | --- | --- |
| Front → services | HTTPS ⟷ HTTP, JSON REST | Commandes (créer, envoyer, supprimer) et lectures (listes, historique). |
| Front ↔ realtime-gateway | WSS ⟷ WS (JSON) | Réception des événements poussés (nouveau message, suppression ⟷ nouveau message seul). |
| auth-service ↔ Google | HTTPS, OAuth 2.0 / OpenID Connect | Vérifier l'identité de l'utilisateur à la connexion. *(option : Google)* |

## 3.3. Cas d'utilisation

![Diagramme de cas d'utilisation — Querelle, périmètre MVP](../images/cas-utilisation-perimetre-mvp.drawio.svg)

*Figure 2 — Diagramme de cas d'utilisation (MVP)* — source éditable : [cas-utilisation-perimetre-mvp.drawio.svg](../images/cas-utilisation-perimetre-mvp.drawio.svg) (diagrams.net / extension VS Code Draw.io Integration)

L'admin serveur hérite de tous les cas d'utilisation du membre et y ajoute la modération de son serveur. Google n'intervient qu'à la connexion *(option : Google)* ; à la première connexion, le membre choisit son pseudo. Les cas en pointillés sont des bonus, codés seulement si le temps le permet. Les fonctionnalités conçues sans être codées (rencontres entre serveurs, messages privés, mentions, classement) n'apparaissent pas ici : elles sont documentées séparément (à rédiger ⟷ mention retirée).


---

# 4. Stratégie de solution

> 🚧 **Brouillon**

> ⚠️ Incohérences non tranchées (communication asynchrone (Redis)) — voir [arc42 §11.2](#112-points-ouverts).

| Problème | Décision | ADR |
| --- | --- | --- |
| Découpage | 4 services alignés sur les domaines : auth, community (serveurs, membres, channels, rôles), message, realtime (WebSocket). | [ADR-0003](../adr/0003-decoupage-services.md) |
| Communication client | REST pour écrire/lire, WebSocket uniquement pour pousser les événements vers le client. | 🚧 |
| Diffusion temps réel | message-service prévient realtime-gateway par un appel HTTP interne ⟷ des événements Redis. En cible (plusieurs instances), un bus d'événements (Kafka ⟷ Redis) prend le relais ([§8.4](#84-passage-à-léchelle-conçu)). | 🚧 |
| Persistance | PostgreSQL, une base par service. | 🚧 |
| Authentification | Connexion avec Google (OAuth 2.0), Google vérifiant l'identité ⟷ pseudo + mot de passe vérifiés par auth-service ; puis auth-service émet son propre JWT RS256 court + refresh token. Chaque service vérifie le JWT localement avec la clé publique. | 🚧 |
| Identifiants de messages | Identifiants triables dans le temps (UUIDv7) → pagination par curseur. | 🚧 |


---

# 5. Vue en briques (containers)

> 🚧 **Brouillon**

> ⚠️ Incohérences non tranchées (reverse proxy, channel → serveur) — voir [arc42 §11.2](#112-points-ouverts).

```mermaid
flowchart TB
    front["Front web<br/>SPA"]
    auth["auth-service"]
    message["message-service"]
    realtime["realtime-gateway"]
    community["community-service"]
    google(["Google"])
    auth_db[("PostgreSQL<br/>auth_db")]
    message_db[("PostgreSQL<br/>message_db")]
    community_db[("PostgreSQL<br/>community_db")]

    front -- "HTTPS ⟷ HTTP" --> auth
    front -- "HTTPS ⟷ HTTP" --> message
    front -- "HTTPS ⟷ HTTP" --> community
    front -- "WSS ⟷ WS /ws" --> realtime

    auth -- "OAuth 2.0<br/>échange du code<br/>(option Google)" --> google
    auth --> auth_db
    message --> message_db
    message -- "nouvel événement<br/>(HTTP interne ⟷ Redis)" --> realtime
    message -- "vérifie appartenance<br/>(HTTP, cache 30 s)" --> community
    realtime -- "vérifie appartenance" --> community
    community --> community_db
```

*Figure 3 — Vue en briques (containers)*

Le front appelle directement chaque service ⟷ passe par un reverse proxy (Traefik). Les routes /internal/* ne sont accessibles que sur le réseau Docker interne, jamais depuis le navigateur.

## 5.1. Responsabilités et API

Le contrat d'API (routes par service et protocole WebSocket) est dans [docs/api](../api/README.md).

## 5.2. Modèle de données (MVP)

```mermaid
erDiagram
    %% auth_db
    USER {
        uuid id PK
        string google_sub UK "identifiant Google"
        string username UK "pseudo"
        timestamp created_at
    }
    REFRESH_TOKEN {
        uuid id PK
        uuid user_id
        string token_hash
        timestamp expires_at
    }

    %% community_db
    SERVER {
        uuid id PK
        string name
        string tag "bonus"
        uuid owner_id
    }
    MEMBERSHIP {
        uuid server_id PK
        uuid user_id PK
        string role "owner, admin ou member"
    }
    CHANNEL {
        uuid id PK
        uuid server_id
        string name
    }
    INVITE {
        string code PK
        uuid server_id
        timestamp expires_at
    }

    %% message_db
    MESSAGE {
        uuid id PK "UUIDv7"
        uuid channel_id
        uuid server_id
        uuid author_id
        string content
        timestamp created_at
        timestamp deleted_at
    }

    USER ||--o{ REFRESH_TOKEN : "possède"
    SERVER ||--o{ MEMBERSHIP : "contient"
    SERVER ||--|{ CHANNEL : "contient"
    SERVER ||--o{ INVITE : "émet"
    CHANNEL ||--o{ MESSAGE : "contient"
```

*Figure 4 — Modèle de données (MVP)*

USER vit dans auth_db, SERVER / MEMBERSHIP / CHANNEL / INVITE dans community_db, MESSAGE dans message_db. Pas de clé étrangère entre bases : les identifiants sont des références logiques. USER ne garde que l'identifiant Google (google_sub) *(option : Google)* et le pseudo choisi : ni nom réel, ni mot de passe.


---

# 6. Vue d'exécution (scénarios clés)

> 🚧 **Brouillon**

> ⚠️ Incohérences non tranchées (communication asynchrone (Redis), channel → serveur, mode de connexion) — voir [arc42 §11.2](#112-points-ouverts).

## 6.1. Envoi et réception d'un message

```mermaid
sequenceDiagram
    autonumber
    participant alice as Front Alice
    participant message as message
    participant community as community
    participant db as message_db
    participant realtime as realtime
    participant bob as Front Bob

    alice->>message: POST /channels/{id}/messages ⟷ /servers/{sid}/channels/{id}/messages
    message->>community: Alice membre ? (cache 30 s)
    community-->>message: oui
    message->>db: INSERT (id UUIDv7)
    message-->>alice: 201 Created
    message-)realtime: nouvel événement (HTTP interne ⟷ Redis)
    realtime-)bob: op: event, message.created
```

*Figure 5 — Envoi et réception d'un message*

Points à défendre :

* La réponse 201 n'attend pas la diffusion : l'écriture en base est la source de vérité, la diffusion est « au mieux ».

* Si l'événement n'arrive pas (realtime redémarre), le client récupère le message via l'historique ([§6.2](#62-connexion--reconnexion-websocket-et-rattrapage)).

## 6.2. Connexion / reconnexion WebSocket et rattrapage

1. Le front ouvre /ws et envoie {op: auth} → realtime-gateway valide le JWT localement.

2. Pour chaque serveur affiché, {op: subscribe, server_id} → la gateway vérifie l'appartenance auprès de community-service.

3. Après une reconnexion (backoff exponentiel), le front appelle GET /api/channels/{id}/messages?after={dernier_id_reçu} pour combler le trou.

## 6.3. Authentification (connexion Google)

*(option : Google)*

```mermaid
sequenceDiagram
    autonumber
    participant front as Front (navigateur)
    participant auth as auth-service
    participant google as Google

    front->>auth: GET /api/auth/google/login
    auth-->>front: redirection vers Google (state)
    front->>google: connexion + consentement
    google-->>front: redirection vers /callback?code&state
    front->>auth: GET /api/auth/google/callback
    auth->>google: échange du code
    google-->>auth: jeton d'identité (sub)
    auth->>auth: crée le compte à la 1re connexion
    auth-->>front: cookie refresh (httpOnly) + retour à l'app
    front->>auth: POST /api/auth/refresh
    auth-->>front: access token JWT (15 min)
```

*Figure 6 — Connexion avec Google*

* Querelle ne voit jamais le mot de passe : Google s'en charge. Le paramètre state protège contre la falsification de requête (CSRF).

* À la 1re connexion, le compte est créé et le front demande de choisir un pseudo (PATCH /api/auth/me).

* Ensuite, Querelle n'appelle plus Google : chaque service vérifie le JWT avec la clé publique de jwks.json. À expiration (15 min), le front appelle POST /api/auth/refresh.


---

# 7. Vue de déploiement

> 🚧 **Brouillon**

> ⚠️ Incohérences non tranchées (reverse proxy, HTTPS / WSS, Prometheus / Grafana) — voir [arc42 §11.2](#112-points-ouverts).

## 7.1. MVP (rendu et démo)

docker compose up lance : front, auth, community, message, realtime et postgres (1 instance, 3 bases).

Configuration par variables d'environnement (.env.example fourni), aucun secret commité. Les identifiants du client OAuth Google (GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET) vont dans .env ; le README explique comment les créer. *(option : Google)*

```mermaid
flowchart LR
    subgraph poste["«device» Poste de l'utilisateur"]
        subgraph nav["«execution environment» Navigateur web"]
            spa["«artifact»<br/>Application front (SPA)<br/><small>HTML / JS / CSS</small>"]
        end
    end

    subgraph hote["«device» Machine hôte (Linux, macOS ou Windows)"]
        subgraph docker["«execution environment» Docker Engine — docker compose up"]
            subgraph reseau["réseau Docker interne"]
                front["«container» front :3000<br/><small>serveur web statique (build du front)</small>"]
                auth["«container» auth-service :8001<br/><small>FastAPI · OAuth, JWT RS256</small>"]
                realtime["«container» realtime-gateway :8004<br/><small>FastAPI · WebSocket, sans état</small>"]
                community["«container» community-service :8002<br/><small>FastAPI · serveurs, membres, channels</small>"]
                message["«container» message-service :8003<br/><small>FastAPI · messages, historique</small>"]
                subgraph pg["«container» postgres — 1 instance, port 5432 non publié"]
                    auth_db[("auth_db")]
                    community_db[("community_db")]
                    message_db[("message_db")]
                end
                env[/"«file» .env (non commité)<br/><small>GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, clés JWT…</small>"/]
            end
            volume[("volume Docker nommé<br/><small>persistance des données</small>")]
        end
    end

    google["«système externe» Google<br/><small>OAuth 2.0 / OpenID Connect<br/>accounts.google.com</small>"]

    spa -- "HTTP :3000" --> front
    spa -- "HTTPS ⟷ HTTP (REST)" --> auth
    spa -- "WSS ⟷ WS" --> realtime
    spa -- "HTTPS ⟷ HTTP (REST)" --> community
    spa -- "HTTPS ⟷ HTTP (REST)" --> message
    spa -. "redirection du navigateur vers Google (consentement)" .-> google

    auth -- "HTTPS (vérification du jeton Google)" --> google
    realtime -- "/internal appartenance" --> community
    message -- "/internal appartenance" --> community
    message -- "POST /internal/events<br/>(option HTTP interne)" --> realtime

    auth --> auth_db
    community --> community_db
    message --> message_db
    pg --- volume
    env -.- auth

    note["Note — MVP :<br/>• un conteneur par service<br/>• le front appelle chaque service directement (pas de proxy ⟷ Traefik en entrée)<br/>• /internal/* et PostgreSQL restent sur le réseau Docker interne<br/>• les données survivent aux redémarrages (volume)"]
    note ~~~ spa
```

*Figure 7 — Diagramme de déploiement (MVP)* *(options : accès direct, Google)*

Tous les conteneurs tournent sur une seule machine et communiquent par le réseau Docker interne. Le navigateur appelle directement chaque service sur son port publié ⟷ passe par un reverse proxy (Traefik) (REST) et realtime-gateway en WebSocket. Les appels /internal/* (appartenance, diffusion des événements) et PostgreSQL ne sont jamais exposés à l'extérieur. Les secrets sont lus dans le fichier .env, et les données survivent aux redémarrages grâce au volume pgdata. Le déploiement cible, avec plusieurs instances, est décrit en 7.2.

## 7.2. Cible conçue (non réalisée)

| Élément | Cible |
| --- | --- |
| PostgreSQL | Instance managée par service, primaire + réplique en lecture (historique servi par les répliques). |
| Temps réel | Plusieurs instances de realtime-gateway reliées par un bus d'événements (Kafka ⟷ Redis). |
| Entrée | Load balancer avec support WebSocket ; pas de sticky session nécessaire (gateway sans état). |
| Supervision | Prometheus + Grafana pour suivre latence, trafic, erreurs et saturation (conçu ⟷ livré dans le MVP). |


---

# 8. Concepts transverses

> 🚧 **Brouillon**

> ⚠️ Incohérences non tranchées (mode de connexion, communication asynchrone (Redis), cache d'appartenance, HTTPS / WSS, Prometheus / Grafana, Q2 et bus d'événements) — voir [arc42 §11.2](#112-points-ouverts).

## 8.1. Sécurité

* *(option : Google)* Connexion déléguée à Google (OAuth 2.0) : aucun mot de passe stocké ; auth-service vérifie la signature et le destinataire du jeton Google.

* JWT RS256 : seul auth-service détient la clé privée ; le refresh token est dans un cookie httpOnly (inaccessible au JavaScript).

* Autorisation dans chaque service : défense en profondeur.

* Le token WebSocket est envoyé dans le premier message, pas dans l'URL (les URL finissent dans les logs).

## 8.2. Observabilité

* Santé : chaque service expose /health.

* Logs : JSON sur la sortie standard, avec request_id, service, route, status, duration_ms. Le request_id est propagé entre services pour suivre une requête de bout en bout.

* Conçu ⟷ livré dans le MVP : métriques Prometheus et dashboards Grafana ([§7.2](#72-cible-conçue-non-réalisée)).

## 8.3. Résilience

* Timeouts explicites (ex. 2 s) sur les appels HTTP entre services.

* Cache de l'appartenance (30 s) dans message-service et realtime : community-service brièvement indisponible ≠ messagerie indisponible. Si community-service est indisponible : entrée expirée servie ⟷ refus. À l'exclusion d'un membre : cache invalidé ⟷ délai ≤ 30 s accepté.

## 8.4. Passage à l'échelle (conçu)

| Goulot d'étranglement | Réponse prévue |
| --- | --- |
| Nombre de connexions WebSocket | Plusieurs instances de realtime-gateway. Un bus d'événements (Kafka ⟷ Redis) remplace l'appel HTTP interne pour que chaque instance reçoive les messages de ses clients. |
| Volume de messages en base | Index (channel_id, id DESC), puis partitionnement par channel_id. |
| Lecture de l'historique | Répliques en lecture + cache des derniers messages par channel. |
| Couplage message → community | Copie locale des appartenances, mise à jour par événements, au lieu d'un appel HTTP. |

## 8.5. Qualité du code

* Un template commun de service (structure, config, logs, health) pour ne pas dupliquer l'effort × 4.

* Tests : unitaires (pytest) + tests d'API par service.


---

# 9. Décisions d'architecture

Les ADR sont dans le dossier [adr/](../adr/README.md). Récapitulatif :

| ADR | Décision | Statut |
| --- | --- | --- |
| [0001](../adr/0001-utiliser-des-adr.md) | Consigner les décisions dans des ADR | Acceptée |
| [0002](../adr/0002-monorepo.md) | Monorepo (front + microservices) | Acceptée |
| [0003](../adr/0003-decoupage-services.md) | Découpage en 4 services | Acceptée |
| [0004](../adr/0004-python-fastapi.md) | Back en Python / FastAPI | Acceptée |

D'autres choix décrits dans ce document (marqués 🚧) sont en cours de discussion. Ils seront ajoutés ici une fois formalisés en ADR.


---

# 10. Exigences de qualité — scénarios

> ⚠️ Incohérences non tranchées (cache d'appartenance (QS-3, QS-4)) — voir [arc42 §11.2](#112-points-ouverts).

| ID | Qualité | Stimulus | Réponse attendue | Mesure |
| --- | --- | --- | --- | --- |
| QS-1 | Performance | 100 utilisateurs envoient 1 msg/s chacun | Les messages sont reçus par les abonnés | p95 bout-en-bout < 500 ms |
| QS-2 | Disponibilité | Redémarrage du service realtime | Les clients se reconnectent et rattrapent | 0 message perdu, reconnexion < 5 s |
| QS-3 | Disponibilité | community-service indisponible 20 s | Les membres déjà actifs continuent à écrire | 0 erreur d'envoi ⟷ erreurs possibles après expiration du cache (30 s) |
| QS-4 | Sécurité | Un non-membre poste dans un channel | Refus | 403 immédiat ⟷ 403 sous 30 s (membre exclu), événement journalisé |
| QS-5 | Portabilité | Une personne extérieure clone le dépôt | Le projet tourne | docker compose up + README, < 10 min |

Idéalement, QS-1 et QS-2 sont démontrés (script de charge k6/Locust + docker restart du service realtime pendant la démo).


---

# 11. Risques et dette technique

## 11.1. Risques

| Risque | Impact | Mitigation |
| --- | --- | --- |
| Délai très court | MVP incomplet | Périmètre réduit, template de service commun, front branché tôt sur des mocks du contrat [§5.1](../api/README.md). |
| WebSocket : partie la plus délicate | Démo cassée | La prototyper en priorité. |
| Une seule instance realtime dans le MVP | Pas de haute disponibilité du temps réel | Rattrapage via l'historique ([§6.2](#62-connexion--reconnexion-websocket-et-rattrapage)) ; bus d'événements en cible ([§8.4](#84-passage-à-léchelle-conçu)). |
| Dépendance à Google *(option : Google)* | Connexion impossible si Google est indisponible ou si le client OAuth n'est pas configuré | README pas à pas pour créer le client OAuth ; identifiants de test fournis aux enseignants. |
| « Bus factor » : chacun doit savoir répondre sur tout | Mauvaise note individuelle | Revue croisée des PR. |

## 11.2. Points ouverts

Incohérences connues entre les documents, non tranchées. Les options sont écrites sur place, séparées par ⟷ (`grep -rn '⟷' docs/` les liste toutes) ; la première est celle de la version actuelle et ne vaut pas préférence. Un contenu qui ne développe qu'une option porte l'étiquette *(option : …)*.

| Point | Options | Emplacements | Constat |
| --- | --- | --- | --- |
| Mode de connexion | Google ⟷ pseudo + mot de passe | §1.1, §3.1, §3.2, §3.3, §4, §5, §6.3, §7.1, §8.1, §11.1, §12, api/README.md, api/auth-service.md | ADR-0003 parle de mots de passe ; l'arc42 et l'API retiennent la connexion Google, sans mot de passe. |
| Communication asynchrone (Redis) | MVP : HTTP interne ⟷ Redis · cible : Kafka ⟷ Redis | §4, §5 (diagramme), §6.1, §7 (diagramme, §7.2), §8.4, api/realtime-gateway.md | Les ADR prévoient des événements Redis et redis-py ; l'arc42 retient un appel HTTP interne (MVP) puis Kafka (cible), sans Redis. |
| Reverse proxy (Traefik) | accès direct ⟷ Traefik | §5, §7.1 (texte, diagramme, légende) | ADR-0002 prévoit infra/traefik ; l'arc42 fait appeler chaque service directement par le navigateur. |
| Invitations | génération : Bonus ⟷ MVP ⟷ code créé avec le serveur · utilisation : MVP ⟷ Bonus | api/community-service.md, §3.3 (diagramme) | Rejoindre un serveur avec un code est MVP, mais générer le code est Bonus : sans génération, personne ne peut rejoindre un serveur. |
| Cache d'appartenance et panne de community | entrée expirée servie ⟷ refus | §8.3, §10 (QS-3) | Avec un cache de 30 s, un membre dont l'entrée a 25 s la perd 5 s après le début d'une panne de 20 s : « 0 erreur d'envoi » n'est pas garanti. |
| Cache d'appartenance et exclusion | cache invalidé ⟷ délai ≤ 30 s accepté | §8.3, §10 (QS-4) | Un membre exclu peut encore poster jusqu'à 30 s, alors que QS-4 attend un 403 pour un non-membre. |
| Q2 et bus d'événements | sans modifier le code ⟷ en remplaçant la diffusion par un bus | §1.2 (Q2) | Q2 promet d'ajouter des instances sans modifier le code ; §8.4 remplace l'appel HTTP interne par Kafka pour plusieurs gateways, ce qui modifie le code. |
| HTTPS / WSS sans TLS | HTTPS ⟷ HTTP · WSS ⟷ WS | §3.1 (diagramme), §3.2, §5 (diagramme), §7 (diagramme) | HTTPS, WSS et le cookie de refresh sont annoncés, mais le MVP n'a ni reverse proxy ni configuration TLS : le navigateur parle aux ports publiés en HTTP / WS. |
| Channel → serveur pour message-service | route interne ⟷ server_id dans l'URL ⟷ copie locale | api/community-service.md, api/message-service.md, §6.1 | POST /api/channels/{id}/messages ne donne que channel_id, mais la vérification d'appartenance exige server_id, et aucune route interne ne fait la correspondance. |
| Prometheus / Grafana | conçu ⟷ livré dans le MVP | §7.2, §8.2 | ADR-0002 place prometheus, grafana et les métriques dans le dépôt ; l'arc42 les dit conçus mais non réalisés. |
| Specs des fonctionnalités conçues | à rédiger ⟷ mention retirée | §3.3 | ADR-0002 et §3.3 renvoient à une documentation séparée des fonctionnalités conçues, qui n'existe pas. |
| Événement de suppression | message.deleted ⟷ pas d'événement | §3.2, api/realtime-gateway.md | §3.2 annonce des événements de suppression, mais le protocole WebSocket ne documente que message.created. |


---

# 12. Glossaire

| Terme | Définition |
| --- | --- |
| ADR | Architecture Decision Record : fiche courte qui consigne une décision, son contexte et ses conséquences. |
| Bus d'événements | Système qui transmet un événement (ex. nouveau message) à tous les services ou instances abonnés. |
| Channel | Fil de discussion textuel dans un serveur. |
| Gateway / realtime | Service qui maintient les connexions WebSocket et pousse les événements. |
| JWT | JSON Web Token : jeton signé qui prouve l'identité de l'utilisateur, vérifiable sans appeler auth-service. |
| OAuth 2.0 / OpenID Connect | Protocoles standard qui permettent de se connecter avec un compte existant (ici Google) sans donner son mot de passe à l'application. *(option : Google)* |
| p95 | 95e percentile : 95 % des mesures sont inférieures à cette valeur. |
| Refresh token | Jeton longue durée qui permet d'obtenir un nouvel access token sans se reconnecter. |
| Serveur (crew) | Communauté regroupant des membres et des channels. |
| Tag de clan | Courte étiquette (ex. [NRV]) d'un serveur, affichée à côté du pseudo. |

