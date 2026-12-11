[← Documentation](../README.md)

# Architecture Decision Records

Format MADR simplifié, une page maximum par ADR (voir [ADR-0001](0001-utiliser-des-adr.md)).

| ADR | Décision | Statut |
| --- | --- | --- |
| [0001](0001-utiliser-des-adr.md) | Consigner les décisions d'architecture dans des ADR | Acceptée |
| [0002](0002-monorepo.md) | Un seul dépôt pour le front et les services | Acceptée |
| [0003](0003-decoupage-services.md) | Découpage en 4 services alignés sur les domaines | Remplacée par 0012 |
| [0004](0004-python-fastapi.md) | Python + FastAPI pour tous les services back | Acceptée |
| [0005](0005-rest-ecriture-websocket-push.md) | REST pour les commandes, WebSocket pour la diffusion | Proposée |
| [0006](0006-broker-pub-sub.md) | Redis Pub/Sub pour la diffusion temps réel entre instances | Proposée |
| [0007](0007-postgresql-base-par-service.md) | PostgreSQL, une base par service | Proposée |
| [0008](0008-authentification-jwt.md) | Connexion Google, JWT RS256 court + refresh token rotatif | Proposée |
| [0009](0009-reverse-proxy-traefik.md) | Traefik comme point d'entrée unique | Proposée |
| [0010](0010-verification-appartenance.md) | Vérification d'appartenance par realtime : route interne, événement `member.removed` | Proposée |
| [0011](0011-front-vue-typescript.md) | Vue pour le front | Proposée |
| [0012](0012-fusion-chat.md) | Fusion de community et message en un service chat | Proposée |
| [0013](0013-tls-traefik.md) | HTTPS / WSS terminés par Traefik : auto-signé en local, Let's Encrypt une fois hébergé | Proposée |

Les choix encore non tranchés sont listés dans l'[arc42 §11.2](../arc42/arc42-draft.md#112-points-ouverts) ; ils feront l'objet d'une ADR une fois décidés.
