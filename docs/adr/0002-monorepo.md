# ADR-0002 — Un seul dépôt pour le front et les services

- **Statut** : Acceptée  
- **Date** : 2026-12-03

## Contexte

Plusieurs services, des documents de conception, un docker-compose. L'équipe est petite et le délai court.

## Décision

Monorepo :

On place tous les services dans le dossier ‘services/’.

```
querelle/
├── docs/            (arc42, adr, user-stories, specs des fonctionnalités conçues)
├── frontend/
├── services/
    ├──service1
    ├──service2
    └── ...

├── libs/common/     (config, logs JSON, métriques, vérification JWT — partagés)
├── infra/           (prometheus, grafana, traefik)
└── docker-compose.yml
```

&nbsp;

Stratégie Git : branches courtes feat/..., PR relue avant merge sur main, merge en fast-forward / rebase pour garder un historique linéaire. Conventional Commits avec un scope par service (feat(message): ...).

## Alternatives

- **Un dépôt par service** : reflète l'indépendance de déploiement réelle des microservices, mais multiplie la CI, les versions de la lib commune et la coordination — coût disproportionné pour 12 jours.

## Conséquences

- (+) Un seul docker compose up, une seule PR pour un changement d'API front \+ back.  
- (+) Le scope des commits rend la contribution de chacun lisible.  
- (−) Risque de couplage par la lib commune : elle ne doit contenir que de la technique, jamais de modèle métier.  
- (−) La CI doit ne reconstruire que les services modifiés (filtres de chemins).