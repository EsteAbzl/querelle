# ADR-0001 — Consigner les décisions d'architecture dans des ADR

- **Statut** : Acceptée  
- **Date** : 2026-12-03  
- **Décideurs** : toute l'équipe

## Contexte

Le sujet exige que les choix structurants soient tracés, et qu'une autre équipe puisse reprendre le projet. Chaque membre doit pouvoir justifier à l'oral des choix qu'il n'a pas faits lui-même.

## Décision

Toute décision difficile à défaire (découpage, protocole, base de données, sécurité) fait l'objet d'une ADR dans `docs/adr/`, numérotée, au format .md. Une ADR est ajoutée par une PR relue par au moins un autre membre.

## Conséquences

- (+) Historique du raisonnement, matière directe pour l'oral.  
- (+) Les revues de PR d'ADR obligent chacun à connaître toutes les décisions.  
- (−) Un peu de temps de rédaction : viser une page maximum par ADR.