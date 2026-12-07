# ADR-0004 — Python \+ FastAPI pour tous les services back

- **Statut** : Acceptée  
- **Date** : 2026-12-03

## Contexte

Délai court, équipe déjà familière avec FastAPI (utilisé en cours). Besoin de REST, de WebSocket et d'asynchronisme (beaucoup d'attente d'E/S : BDD, Redis, connexions WS).

## Décision

Python 3.12+, FastAPI (ASGI, uvicorn), SQLAlchemy 2 async \+ Alembic, Pydantic pour les schémas, redis-py asyncio, pytest. Même stack pour les 4 services, à partir d'un template commun.

## Alternatives

- **Rust:** Meilleur en termes de performance, mais manque de compétence pour le timing donné.

## Conséquences

- (+) Productivité, OpenAPI généré automatiquement (contrat pour le front).  
- (−) Performance moindre comparée à Rust