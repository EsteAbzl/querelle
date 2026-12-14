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
11. [Risques et dette technique](#11-risques-et-dette-technique)
12. [Glossaire](#12-glossaire)


---

# 1. Introduction et objectifs

## 1.1. Le produit

Querelle est une messagerie communautaire (type Discord) pour supporters « ultras » / hooligans : les utilisateurs se regroupent en serveurs (crews), discutent dans des channels en temps réel, et (à terme) organisent des rendez-vous entre serveurs. La connexion se fait avec un compte Google.

## 1.2. Objectifs de qualité (top 4, par priorité)

| # | Objectif | Scénario concret |
| --- | --- | --- |
| Q1 | Temps réel | Un message envoyé apparaît chez les autres membres connectés du channel en < 500 ms. |
| Q2 | Scalabilité horizontale | Si le nombre d'utilisateurs est multiplié par 10, on ajoute des instances sans modifier le code. Le MVP ne déploie qu'une instance de realtime, mais la diffusion passe déjà par Redis Pub/Sub (ADR-0006). |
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
| Technique | Front en Lit / React / Vue / Angular (ICC) : Vue retenu (ADR-0011). Back en Python / FastAPI (choix d'équipe, ADR-0004). |
| Technique | Le projet doit pouvoir être lancé par une personne extérieure avec la seule documentation → docker compose up. |
| Conventions | Monorepo (ADR-0002), ADR au format MADR simplifié. |


---

# 3. Contexte et périmètre

> 🚧 **Brouillon**

## 3.1. Contexte métier

```mermaid
flowchart LR
    membre(["Membre / Admin de serveur"])
    exploitant(["Exploitant"])
    querelle["Querelle"]
    google["Google"]

    membre -- "HTTPS (REST) + WSS" --> querelle
    exploitant -- "Logs, /health" --> querelle
    querelle -- "Connexion OAuth 2.0" --> google
```

*Figure 1 — Contexte métier*

Système externe : Google, pour la connexion (OAuth 2.0 / OpenID Connect).

## 3.2. Contexte technique

| Canal | Protocole | Usage |
| --- | --- | --- |
| Front → services (via Traefik) | HTTPS, JSON REST | Commandes (créer, envoyer, supprimer) et lectures (listes, historique). |
| Front ↔ realtime (via Traefik) | WSS (JSON) | Réception des événements poussés (nouveau message, suppression). |
| auth ↔ Google | HTTPS, OAuth 2.0 / OpenID Connect | Vérifier l'identité de l'utilisateur à la connexion. |

## 3.3. Cas d'utilisation

![Diagramme de cas d'utilisation — Querelle, périmètre MVP](../images/cas-utilisation-perimetre-mvp.drawio.svg)

*Figure 2 — Diagramme de cas d'utilisation (MVP)* — source éditable : [cas-utilisation-perimetre-mvp.drawio.svg](../images/cas-utilisation-perimetre-mvp.drawio.svg) (diagrams.net / extension VS Code Draw.io Integration)

L'admin serveur hérite de tous les cas d'utilisation du membre et y ajoute la modération de son serveur. Google n'intervient qu'à la connexion ; à la première connexion, le membre choisit son pseudo. Les cas en pointillés sont des bonus, codés seulement si le temps le permet. Les fonctionnalités conçues sans être codées (rencontres entre serveurs, messages privés, mentions, classement) n'apparaissent pas ici.


---

# 4. Stratégie de solution

> 🚧 **Brouillon**

| Problème | Décision | ADR |
| --- | --- | --- |
| Découpage | 3 services alignés sur les domaines : auth, chat (serveurs, membres, rôles, channels, messages ; deux modules séparés par une frontière interne), realtime (WebSocket). | [ADR-0012](../adr/0012-fusion-chat.md) |
| Communication client | REST pour écrire/lire, WebSocket uniquement pour pousser les événements vers le client (aucun message métier sur la WebSocket). | [ADR-0005](../adr/0005-rest-ecriture-websocket-push.md) |
| Diffusion temps réel | chat publie les événements sur Redis Pub/Sub, un topic par serveur `server:{server_id}` (messages, channels, arrivées et départs de membres, suppression du serveur) ; chaque instance de realtime s'abonne aux serveurs de ses clients. Événements durables (NATS JetStream ou Kafka) seulement quand de nouveaux consommateurs en auront besoin ([§8.4](#84-passage-à-léchelle-conçu)). | [ADR-0006](../adr/0006-broker-pub-sub.md) |
| Autorisation | chat vérifie l'appartenance localement (requête SQL dans la même transaction). realtime la vérifie auprès de chat (route interne, sans cache) à chaque `subscribe` ; `member.removed` et `server.deleted`, publiés sur `server:{server_id}`, désabonnent aussitôt les membres retirés. | [ADR-0010](../adr/0010-verification-appartenance.md) |
| Point d'entrée | Traefik comme point d'entrée unique : seul conteneur publié, même origine pour le front et l'API, répartition de charge entre les instances ; il termine TLS (certificat auto-signé en local, Let's Encrypt une fois hébergé, [ADR-0013](../adr/0013-tls-traefik.md)). | [ADR-0009](../adr/0009-reverse-proxy-traefik.md) |
| Front | Vue (SPA en TypeScript, build Vite), choisi pour sa simplicité. | [ADR-0011](../adr/0011-front-vue-typescript.md) |
| Persistance | PostgreSQL, une base par service (1 instance, 2 bases dans le MVP : `auth_db`, `chat_db`). | [ADR-0007](../adr/0007-postgresql-base-par-service.md) |
| Authentification | Connexion avec Google (OAuth 2.0), Google vérifiant l'identité (plus une connexion de démo, désactivée par défaut, pour les tests) ; puis auth émet son propre JWT RS256 court (15 min) + refresh token rotatif. Chaque service vérifie le JWT localement avec la clé publique. | [ADR-0008](../adr/0008-authentification-jwt.md) |
| Identifiants de messages | Identifiants triables dans le temps (UUIDv7, générés par PostgreSQL 18) → pagination par curseur. | [ADR-0007](../adr/0007-postgresql-base-par-service.md) |


---

# 5. Vue en briques (containers)

> 🚧 **Brouillon**

```mermaid
flowchart TB
    front["Front web<br/>SPA"]
    traefik["Traefik<br/>reverse proxy"]
    auth["auth"]
    chat["chat<br/><small>module community · module messages</small>"]
    realtime["realtime"]
    google(["Google"])
    auth_db[("PostgreSQL<br/>auth_db")]
    chat_db[("PostgreSQL<br/>chat_db")]
    redis[("Redis<br/>Pub/Sub")]

    front -- "HTTPS" --> traefik
    front -- "WSS /ws" --> traefik
    traefik -- "/api/auth/*" --> auth
    traefik -- "/api/servers/*, /api/invites/*<br/>/api/channels/*, /api/messages/*" --> chat
    traefik -- "/ws" --> realtime

    auth -- "OAuth 2.0<br/>échange du code" --> google
    auth --> auth_db
    chat --> chat_db
    chat -- "PUBLISH server:{id}<br/>(message.created, message.deleted,<br/>member.added, member.removed, server.deleted,<br/>channel.created, channel.renamed)" --> redis
    realtime -- "SUBSCRIBE server:{id}" --> redis
    realtime -- "vérifie appartenance<br/>(HTTP, sans cache)" --> chat
```

*Figure 3 — Vue en briques (containers)*

Le front passe par Traefik, seul point d'entrée ([ADR-0009](../adr/0009-reverse-proxy-traefik.md)) : il route chaque préfixe vers le bon service et répartit la charge entre ses instances. Une seule règle couvre chat : il n'y a plus de conflit de préfixe sur `/api/servers`. Les routes /internal/* ne sont pas routées : elles ne sont accessibles que sur le réseau Docker interne, jamais depuis le navigateur.

chat ne fait **aucun appel synchrone** à un autre service : l'appartenance est vérifiée par une requête SQL locale, dans la même transaction que l'écriture. Seul realtime appelle chat (route interne, au `subscribe` et à chaque nouvelle authentification sur la WebSocket). Redis ne porte qu'un type de topic, `server:{id}` : il transporte les messages **et** les révocations, qui arrivent ainsi uniquement aux instances de realtime concernées, dans l'ordre où chat les a publiés.

## 5.1. Responsabilités et API

| Service | Responsabilité | Dépend de |
| --- | --- | --- |
| auth | Connexion Google, comptes et jetons. Ne connaît rien des serveurs. | Google, `auth_db` |
| chat | Serveurs, membres, rôles, invitations, channels **et** messages (écriture, stockage, historique). Source de vérité des autorisations. Publie sur `server:{id}` les événements de message, de channels et de membres (`member.added`, `member.removed`), et `server.deleted`. | `chat_db`, Redis (publication seulement) |
| realtime | Ne stocke rien : garde les connexions WebSocket et pousse les événements aux clients. | Redis (abonnement), chat (route interne) |

chat est découpé en deux modules :

| Module | Contenu | Règle |
| --- | --- | --- |
| `community` | Serveurs, appartenances, rôles, invitations, channels, route interne | — |
| `messages` | Écriture, historique, suppression | N'accède aux appartenances que par une seule fonction, `membership.get_role(server_id, user_id, channel_id)` ; n'importe rien du module `community` |

Cette frontière permet de ressortir `messages` en service séparé si son volume l'exige ([§8.4](#84-passage-à-léchelle-conçu)) : `get_role` deviendrait alors un appel HTTP ou une lecture dans une copie locale des appartenances.

Le contrat d'API public est inchangé (mêmes routes, mêmes corps) ; il est décrit dans [docs/api](../api/README.md) ([chat](../api/chat.md), [realtime](../api/realtime.md)).

## 5.2. Modèle de données (MVP)

```mermaid
erDiagram
    %% auth_db
    USER {
        uuid id PK
        string google_sub UK "identifiant Google, ou demo:uuid"
        string username UK "pseudo"
        timestamp created_at
    }
    REFRESH_TOKEN {
        uuid id PK
        uuid user_id
        uuid family_id "session (rotation)"
        string token_hash
        timestamp expires_at
        timestamp used_at
        timestamp revoked_at
    }

    %% chat_db
    SERVER {
        uuid id PK
        string name
    }
    MEMBERSHIP {
        uuid server_id PK, FK
        uuid user_id PK
        string username "copié du JWT"
        string role "admin ou user"
    }
    CHANNEL {
        uuid id PK
        uuid server_id FK
        string name
    }
    INVITE {
        string code PK
        uuid server_id FK
        timestamp expires_at
    }
    MESSAGE {
        uuid id PK "UUIDv7"
        uuid channel_id FK "(channel_id, server_id)"
        uuid server_id FK "(channel_id, server_id)"
        uuid author_id
        string author_username "copié du JWT"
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

Chaque refresh token appartient à une famille (une session) : il est remplacé à chaque utilisation (used_at), et la réutilisation d'un token déjà utilisé révoque toute la famille, sauf dans les 10 s qui suivent sa rotation (plusieurs onglets) ([ADR-0008](../adr/0008-authentification-jwt.md)). Les messages sont indexés par (channel_id, id DESC) pour l'historique paginé ([ADR-0007](../adr/0007-postgresql-base-par-service.md)).

Deux rôles par serveur, stockés dans MEMBERSHIP.role : admin (modération du serveur) et user (membre). Le créateur d'un serveur en devient admin ; c'est le seul admin du serveur (index unique partiel) : le MVP ne permet pas de nommer d'autres admins. Si l'admin quitte le serveur, le serveur est supprimé.

USER vit dans auth_db ; SERVER, MEMBERSHIP, CHANNEL, INVITE et MESSAGE vivent dans chat_db. Entre les deux bases, pas de clé étrangère : user_id et author_id sont des références logiques. **Dans chat_db, les clés étrangères sont réelles** :

* MESSAGE référence le couple (CHANNEL.id, CHANNEL.server_id) : la base garantit qu'un message est dans un channel de son propre serveur.
* Toutes les clés vers SERVER sont en ON DELETE CASCADE : supprimer un serveur supprime ses appartenances, invitations, channels **et messages** dans la même transaction. Il n'y a plus de messages orphelins à purger.

MEMBERSHIP.username et MESSAGE.author_username sont copiés du JWT pour afficher les membres et l'historique sans appeler auth. Un pseudo modifié (ACC-02) n'est pas répercuté sur les messages déjà écrits ; dans MEMBERSHIP, il est mis à jour quand l'utilisateur recharge ses serveurs.

USER ne garde que l'identifiant Google (google_sub, ou demo:<uuid> pour un compte de démo) et le pseudo choisi : ni nom réel, ni mot de passe.

---

# 6. Vue d'exécution (scénarios clés)

> 🚧 **Brouillon**

## 6.1. Envoi et réception d'un message

```mermaid
sequenceDiagram
    autonumber
    participant alice as Front Alice
    participant chat as chat
    participant db as chat_db
    participant redis as Redis
    participant realtime as realtime
    participant bob as Front Bob

    alice->>chat: POST /api/servers/{sid}/channels/{id}/messages
    chat->>db: BEGIN ; Alice membre de sid, channel dans sid ? (requête locale)
    chat->>db: INSERT (id UUIDv7) ; COMMIT
    chat-->>alice: 201 Created
    chat-)redis: PUBLISH server:{sid} message.created
    redis-)realtime: événement (instances abonnées)
    realtime-)bob: op: event, message.created
```

*Figure 5 — Envoi et réception d'un message*

Points à défendre :

* Aucun appel à un autre service sur le chemin d'écriture : l'appartenance est vérifiée par chat dans la même transaction que l'insertion ([ADR-0012](../adr/0012-fusion-chat.md)).

* La réponse 201 n'attend pas la diffusion : l'écriture en base est la source de vérité, la diffusion est « au mieux ». L'événement est publié après le commit ; un échec de publication ne fait pas échouer la requête.

* L'émetteur reçoit son message deux fois (réponse 201 + événement) : le front dédoublonne par id ([ADR-0005](../adr/0005-rest-ecriture-websocket-push.md)).

* Redis Pub/Sub est « at-most-once » : si l'événement n'arrive pas (realtime ou Redis redémarre), le client récupère le message via l'historique ([§6.2](#62-connexion--reconnexion-websocket-et-rattrapage)).

## 6.2. Connexion / reconnexion WebSocket et rattrapage

1. Le front ouvre /ws et envoie {op: auth} → realtime valide le JWT localement.

2. Pour chaque serveur affiché, {op: subscribe, server_id} → la gateway s'abonne au topic Redis server:{server_id} si aucun de ses clients ne l'était déjà (désabonnement quand le dernier part) et attend la confirmation, **puis** vérifie l'appartenance auprès de chat, et confirme ({op: subscribed}). Dans cet ordre, un retrait publié pendant la vérification est forcément reçu ([ADR-0010](../adr/0010-verification-appartenance.md)). Ensuite seulement, le front charge l'historique et dédoublonne par id.

3. Avant l'expiration de l'access token (15 min), le front obtient un token frais (POST /api/auth/refresh) et renvoie {op: auth} sur la même connexion ; la gateway revérifie alors l'appartenance de chaque abonnement et désabonne le client des serveurs qu'il a quittés ou dont il a été exclu (filet de sécurité : normalement, l'événement member.removed ou server.deleted l'a déjà désabonné, [ADR-0010](../adr/0010-verification-appartenance.md)). Sans renouvellement, la gateway ferme la connexion.

4. Après une reconnexion (backoff exponentiel), et à chaque ouverture d'un channel, le front appelle GET /api/servers/{sid}/channels/{id}/messages?after={dernier_id_reçu} pour combler le trou.

Si la gateway perd sa connexion à Redis, elle ferme les WebSockets de ses clients (code 4003) pour les forcer à se reconnecter et rattraper.

## 6.3. Authentification (connexion Google)

```mermaid
sequenceDiagram
    autonumber
    participant front as Front (navigateur)
    participant auth as auth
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
    auth-->>front: access token JWT (15 min) + nouveau cookie refresh (rotation)
```

*Figure 6 — Connexion avec Google*

* Querelle ne voit jamais le mot de passe : Google s'en charge. Le paramètre state protège contre la falsification de requête (CSRF).

* À la 1re connexion, le compte est créé et le front demande de choisir un pseudo (PATCH /api/auth/me).

* Connexion de démo (si AUTH_DEMO_LOGIN=true) : POST /api/auth/demo/login remplace les étapes 1 à 9 ; le compte est créé sans Google et le front passe directement au choix du pseudo.

* Ensuite, Querelle n'appelle plus Google : chaque service vérifie le JWT avec la clé publique de jwks.json. À expiration (15 min), le front appelle POST /api/auth/refresh : l'ancien refresh token est consommé et un nouveau est posé en cookie. Si un refresh token déjà utilisé est présenté (vol probable), toute la session est révoquée (ADR-0008).


---

# 7. Vue de déploiement

> 🚧 **Brouillon**

## 7.1. MVP (rendu et démo)

docker compose up lance, en une seule instance chacun : traefik, front, auth, chat, realtime, postgres 18 (1 instance, 2 bases) et redis (Pub/Sub, non exposé).

Configuration par variables d'environnement (.env.example fourni), aucun secret commité. La clé privée JWT n'est fournie qu'à auth. Les identifiants du client OAuth Google (GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET) vont dans .env ; le README explique comment les créer. AUTH_DEMO_LOGIN=true active la connexion de démo, qui ne demande ni compte Google ni client OAuth (désactivée par défaut). Sans GOOGLE_CLIENT_ID, auth démarre quand même ; seule la connexion Google est indisponible.

```mermaid
flowchart LR
    subgraph poste["«device» Poste de l'utilisateur"]
        subgraph nav["«execution environment» Navigateur web"]
            spa["«artifact»<br/>Application front (SPA)<br/><small>HTML / JS / CSS</small>"]
        end
    end

    subgraph hote["«device» Machine hôte (Linux, macOS ou Windows)"]
        subgraph docker["«execution environment» Docker Engine — docker compose up"]
            traefik["«container» traefik<br/><small>reverse proxy, TLS, ports 80 → 443 publiés</small>"]
            subgraph reseau["réseau Docker interne"]
                front["«container» front :3000<br/><small>serveur web statique (build du front)</small>"]
                auth["«container» auth :8001<br/><small>FastAPI · OAuth, JWT RS256</small>"]
                realtime["«container» realtime :8004<br/><small>FastAPI · WebSocket, sans état</small>"]
                chat["«container» chat :8002<br/><small>FastAPI · serveurs, membres, channels, messages</small>"]
                subgraph pg["«container» postgres — 1 instance, port 5432 non publié"]
                    auth_db[("auth_db")]
                    chat_db[("chat_db")]
                end
                redis[("«container» redis<br/><small>Pub/Sub, port 6379 non publié</small>")]
                env[/"«file» .env (non commité)<br/><small>GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, clés JWT…</small>"/]
            end
            volume[("volume Docker nommé<br/><small>persistance des données</small>")]
        end
    end

    google["«système externe» Google<br/><small>OAuth 2.0 / OpenID Connect<br/>accounts.google.com</small>"]

    spa -- "HTTPS (front, REST)<br/>+ WSS" --> traefik
    traefik -- "/" --> front
    traefik -- "/api/auth/*" --> auth
    traefik -- "/api/servers/*, /api/invites/*, /api/channels/*, /api/messages/*" --> chat
    traefik -- "/ws" --> realtime
    spa -. "redirection du navigateur vers Google (consentement)" .-> google

    auth -- "HTTPS (vérification du jeton Google)" --> google
    realtime -- "/internal appartenance" --> chat
    chat -- "PUBLISH server:{id}" --> redis
    realtime -- "SUBSCRIBE server:{id}" --> redis

    auth --> auth_db
    chat --> chat_db
    pg --- volume
    env -.- auth

    note["Note — MVP :<br/>• un conteneur par service<br/>• Traefik est le seul conteneur publié (80 redirige vers 443) : il termine TLS, sert le front et route l'API et la WebSocket<br/>• /internal/*, PostgreSQL et Redis restent sur le réseau Docker interne<br/>• Traefik expose ses métriques sur un port interne (8082), non publié<br/>• les données survivent aux redémarrages (volume)"]
    note ~~~ spa
```

*Figure 7 — Diagramme de déploiement (MVP)*

Tous les conteneurs tournent sur une seule machine et communiquent par le réseau Docker interne. Le navigateur ne parle qu'à Traefik, seul conteneur publié, en HTTPS / WSS sur `https://localhost` (le port 80 redirige vers 443) ; Traefik termine TLS avec un certificat auto-signé qu'il génère lui-même, à accepter une fois dans le navigateur ([ADR-0013](../adr/0013-tls-traefik.md)). Derrière lui, le trafic interne reste en HTTP. Traefik sert le front et route l'API (REST) et la WebSocket vers les services (une instance par service dans le MVP, dont une seule instance de realtime ; Traefik répartirait la charge entre plusieurs instances en cible, [ADR-0009](../adr/0009-reverse-proxy-traefik.md)). Les appels /internal/* (appartenance), PostgreSQL et Redis ne sont jamais exposés à l'extérieur. Traefik expose aussi ses métriques (débit, codes de statut, latence par service) sur un port interne non publié ; aucun conteneur ne les collecte dans le MVP ([§8.2](#82-observabilité)). Les secrets sont lus dans le fichier .env, et les données survivent aux redémarrages grâce au volume pgdata. Le déploiement cible, avec plusieurs instances, est décrit en 7.2.

## 7.2. Cible conçue (non réalisée)

| Élément | Cible |
| --- | --- |
| PostgreSQL | Instance managée par service, primaire + réplique en lecture (historique servi par les répliques). |
| chat | Plusieurs instances derrière Traefik ; ressortir le module `messages` en service quand son volume l'exige ([§8.4](#84-passage-à-léchelle-conçu)). |
| Temps réel | Plusieurs instances de realtime reliées par Redis Pub/Sub (Redis répliqué ou managé), sans changement de code. |
| Entrée | Load balancer avec support WebSocket ; pas de sticky session nécessaire (gateway sans état). Certificat Let's Encrypt obtenu et renouvelé par Traefik (`docker-compose.prod.yml`), HSTS ; aucun changement dans les services ([ADR-0013](../adr/0013-tls-traefik.md)). |
| Supervision | Collecte et affichage des métriques, d'abord celles déjà exposées par Traefik ([§8.2](#82-observabilité)) puis celles des services, pour suivre latence, trafic, erreurs et saturation ; puis alertes, logs centralisés et traces, ajoutés quand le déploiement compte plusieurs instances. |


---

# 8. Concepts transverses

> 🚧 **Brouillon**

## 8.1. Sécurité

* Connexion déléguée à Google ([ADR-0008](../adr/0008-authentification-jwt.md)) (OAuth 2.0) : aucun mot de passe stocké ; auth vérifie la signature et le destinataire du jeton Google.

* JWT RS256 ([ADR-0008](../adr/0008-authentification-jwt.md)) : seul auth détient la clé privée (fournie par secret, jamais commitée) ; les autres services vérifient signature, iss, aud et exp avec la clé publique de jwks.json, mise en cache (rotation de clé via kid). Access token de 15 min : un token volé reste valide jusqu'à son expiration (risque accepté).

* Refresh token opaque dans un cookie HttpOnly; Secure; SameSite=Strict (inaccessible au JavaScript), stocké haché, renouvelé à chaque utilisation ; réutilisation d'un ancien token ⇒ révocation de la session. La déconnexion révoque la session.

* L'access token reste en mémoire dans le front (jamais dans localStorage) ; plusieurs onglets qui rafraîchissent en même temps sont tolérés par une période de grâce de 10 s.

* Données personnelles : seuls l'identifiant Google (google_sub) et le pseudo sont stockés (ni nom réel, ni e-mail, ni mot de passe) ; ils ne sont pas chiffrés, le refresh token est haché. Rien de sensible à chiffrer.

* Connexion de démo (POST /api/auth/demo/login) : crée un compte sans passer par Google ; uniquement si AUTH_DEMO_LOGIN=true, désactivée par défaut et jamais en production ; avertissement journalisé au démarrage.

* Les rôles ne sont pas dans le JWT : chat les lit dans sa base ; realtime les demande à chat.

* Autorisation dans chaque service : défense en profondeur.

* Transport ([ADR-0013](../adr/0013-tls-traefik.md)) : HTTPS et WSS jusqu'à Traefik, qui termine TLS ; le port 80 redirige vers 443. Certificat auto-signé en local, Let's Encrypt une fois hébergé (avec HSTS). Le trafic interne reste en clair sur le réseau Docker d'une seule machine.

* Le token WebSocket est envoyé dans le premier message, pas dans l'URL (les URL finissent dans les logs), puis renvoyé avant expiration ; sinon la gateway ferme la connexion.

## 8.2. Observabilité

* Santé : chaque service expose `/api/<service>/health`, utilisé par les healthchecks Docker ; il ne vérifie aucune dépendance.

* Logs : JSON sur la sortie standard, avec request_id, service, route, status, duration_ms.

* Corrélation : le request_id est repris de l'en-tête `X-Request-ID` (ou créé) et renvoyé dans la réponse. realtime le transmet à chat lors de la vérification d'appartenance, et les événements Redis le portent : un message se suit de la requête dans chat jusqu'à son relais par realtime (`event_relayed`).

* Métriques : Traefik expose, sur un port interne non publié, le débit, les codes de statut et la latence de chaque service. Rien ne les collecte ni ne les affiche encore.

* Conçu, non livré : collecte et affichage de ces métriques, métriques propres aux services (connexions WebSocket, événements), alertes, logs centralisés et traces, ajoutés quand le déploiement compte plusieurs instances ([§7.2](#72-cible-conçue-non-réalisée)).

## 8.3. Résilience

* Timeouts explicites (ex. 2 s) sur les appels HTTP entre services.

* Redis indisponible : les messages sont toujours enregistrés (201), seule la diffusion est interrompue ; la gateway ferme les WebSockets et les clients rattrapent par l'historique ([§6.2](#62-connexion--reconnexion-websocket-et-rattrapage)).

* Appartenance : chat la vérifie localement, dans la même transaction que l'écriture ; un membre retiré est refusé dès la requête suivante. realtime n'a pas de cache : il interroge chat à chaque subscribe et à chaque nouvelle authentification, et refuse le subscribe si chat ne répond pas (les abonnements existants continuent). Au retrait d'un membre, chat publie member.removed (ou server.deleted à la suppression du serveur) sur server:{server_id} : realtime désabonne aussitôt les membres concernés. Si l'événement est perdu, la revérification à chaque authentification sur la WebSocket les désabonne au plus 15 min plus tard ([ADR-0010](../adr/0010-verification-appartenance.md)).

## 8.4. Passage à l'échelle (conçu)

| Goulot d'étranglement | Réponse prévue |
| --- | --- |
| Nombre de connexions WebSocket | Plusieurs instances de realtime, chacune abonnée sur Redis Pub/Sub aux serveurs de ses clients : aucun changement de code ([ADR-0006](../adr/0006-broker-pub-sub.md)). |
| Volume de messages en base | Index (channel_id, id DESC), puis partitionnement par channel_id. À très grande échelle : Cassandra / ScyllaDB partitionné par channel ([ADR-0007](../adr/0007-postgresql-base-par-service.md)). |
| Lecture de l'historique | Répliques en lecture + cache des derniers messages par channel. |
| Volume de messages dans chat | Ressortir le module `messages` en service (frontière `membership.get_role`, [ADR-0012](../adr/0012-fusion-chat.md)), avec une copie locale des appartenances mise à jour par événements, puis changer son stockage si besoin. |
| Nouveaux consommateurs d'événements (mentions, notifications, classement) | Événements durables et rejouables : NATS JetStream ou Kafka (nouvelle ADR) ; Redis Pub/Sub reste pour le fan-out éphémère. |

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
| [0003](../adr/0003-decoupage-services.md) | Découpage en 4 services | Remplacée par 0012 |
| [0004](../adr/0004-python-fastapi.md) | Back en Python / FastAPI | Acceptée |
| [0005](../adr/0005-rest-ecriture-websocket-push.md) | REST pour les commandes, WebSocket pour la diffusion | Acceptée |
| [0006](../adr/0006-broker-pub-sub.md) | Redis Pub/Sub pour la diffusion temps réel | Acceptée |
| [0007](../adr/0007-postgresql-base-par-service.md) | PostgreSQL, une base par service | Acceptée |
| [0008](../adr/0008-authentification-jwt.md) | Connexion Google, JWT RS256 court + refresh token rotatif | Acceptée |
| [0009](../adr/0009-reverse-proxy-traefik.md) | Traefik comme point d'entrée unique | Acceptée |
| [0010](../adr/0010-verification-appartenance.md) | Vérification d'appartenance par realtime : route interne, member.removed | Acceptée |
| [0011](../adr/0011-front-vue-typescript.md) | Vue pour le front | Acceptée |
| [0012](../adr/0012-fusion-chat.md) | Fusion de community et message en un service chat | Acceptée |
| [0013](../adr/0013-tls-traefik.md) | HTTPS / WSS terminés par Traefik : auto-signé en local, Let's Encrypt une fois hébergé | Acceptée |


---

# 10. Exigences de qualité — scénarios

| ID | Qualité | Stimulus | Réponse attendue | Mesure |
| --- | --- | --- | --- | --- |
| QS-1 | Performance | 100 utilisateurs envoient 1 msg/s chacun | Les messages sont reçus par les abonnés | p95 bout-en-bout < 500 ms |
| QS-2 | Disponibilité | Redémarrage du service realtime | Les clients se reconnectent et rattrapent | 0 message perdu, reconnexion < 5 s |
| QS-3 | Disponibilité | Redémarrage du service chat | Les écritures échouent pendant le redémarrage, puis reprennent ; le temps réel déjà établi continue | Reprise < 5 s ; aucun message déjà acquitté (201) perdu |
| QS-4 | Sécurité | Un non-membre ou un membre exclu poste dans un channel | Refus | 403 immédiat dans tous les cas ; membre exclu désabonné du temps réel dès réception de member.removed, au plus 15 min si l'événement est perdu ; événement journalisé |
| QS-5 | Portabilité | Une personne extérieure clone le dépôt | Le projet tourne | docker compose up + README, < 10 min |

Idéalement, QS-1 et QS-2 sont démontrés (script de charge k6/Locust + docker restart du service realtime pendant la démo).


---

# 11. Risques et dette technique

## 11.1. Risques

| Risque | Impact | Mitigation |
| --- | --- | --- |
| Délai très court | MVP incomplet | Périmètre réduit, template de service commun, front branché tôt sur des mocks du contrat [§5.1](../api/README.md). |
| WebSocket : partie la plus délicate | Démo cassée | La prototyper en priorité. |
| Une seule instance realtime dans le MVP | Pas de haute disponibilité du temps réel | Rattrapage via l'historique ([§6.2](#62-connexion--reconnexion-websocket-et-rattrapage)) ; plusieurs instances derrière un load balancer en cible ([§7.2](#72-cible-conçue-non-réalisée)). |
| Redis unique dans le MVP | Plus de diffusion temps réel tant qu'il est arrêté (l'écriture continue) | Rattrapage via l'historique ; Redis répliqué en cible ([§7.2](#72-cible-conçue-non-réalisée)). |
| PostgreSQL unique dans le MVP | Panne de toutes les données | Volume persistant ; primaire + répliques par service en cible ([§7.2](#72-cible-conçue-non-réalisée)). |
| Fuite de la clé privée JWT | Tokens forgés pour n'importe quel utilisateur | Clé uniquement dans auth, lue depuis .env / secret, jamais commitée ; rotation via kid. |
| Dépendance au service d'authentification Google | Connexion impossible si Google est indisponible ou si le client OAuth n'est pas configuré | Lancement du service auth en mode demo qui permet de se connecter en contournant l'authentification Google (AUTH_DEMO_LOGIN=true, ADR-0008).  |
| chat concentre le trafic des serveurs et des messages | Une surcharge des messages ralentit aussi la gestion des serveurs et la route interne appelée par realtime | Plusieurs instances de chat en cible ; frontière interne pour ressortir `messages` ([ADR-0012](../adr/0012-fusion-chat.md)). |
| « Bus factor » : chacun doit savoir répondre sur tout | Mauvaise note individuelle | Revue croisée des PR. |


---

# 12. Glossaire

| Terme | Définition |
| --- | --- |
| ADR | Architecture Decision Record : fiche courte qui consigne une décision, son contexte et ses conséquences. |
| Channel | Fil de discussion textuel dans un serveur. |
| chat | Service qui regroupe serveurs, membres, rôles, invitations, channels et messages ; source de vérité des autorisations ([ADR-0012](../adr/0012-fusion-chat.md)). |
| Famille de refresh tokens | Suite des refresh tokens d'une même session ; réutiliser un token déjà remplacé révoque toute la famille. |
| Gateway / realtime | Service qui maintient les connexions WebSocket et pousse les événements. |
| JWKS | JSON Web Key Set : document publié par auth contenant les clés publiques (identifiées par kid) qui vérifient les JWT. |
| JWT | JSON Web Token : jeton signé qui prouve l'identité de l'utilisateur, vérifiable sans appeler auth. |
| OAuth 2.0 / OpenID Connect | Protocoles standard qui permettent de se connecter avec un compte existant (ici Google) sans donner son mot de passe à l'application. |
| Pub/Sub | Publication / abonnement : un émetteur publie sur un topic, tous les abonnés connectés reçoivent le message, sans stockage (Redis Pub/Sub). |
| p95 | 95e percentile : 95 % des mesures sont inférieures à cette valeur. |
| Refresh token | Jeton longue durée qui permet d'obtenir un nouvel access token sans se reconnecter. |
| Serveur (crew) | Communauté regroupant des membres et des channels. |
| Topic | Canal nommé d'un système Pub/Sub ; ici un topic par serveur (server:{server_id}), qui porte les messages, les channels créés ou renommés, les arrivées et départs de membres et la suppression du serveur. |

