# ADR-0011 — Vue pour le front

- **Statut** : Proposée  
- **Date** : 2026-12-09

## Contexte

Le front est une application web monopage (SPA) avec un framework parmi Lit, React, Vue et Angular. Elle appelle les services en REST et reçoit les événements par WebSocket (ADR-0005).

## Décision

**Vue**, parce que c'est le plus simple à prendre en main et à utiliser dans le délai : composants monofichiers (template, logique et style au même endroit), réactivité intégrée, et routeur (Vue Router) et gestion d'état (Pinia) officiels. En TypeScript, build avec Vite ; le résultat est un ensemble de fichiers statiques servis par nginx.

## Alternatives

- **React** : plus de choix à faire soi-même (routeur, gestion d'état) et plus de code pour la même réactivité.  
- **Angular** : cadre complet mais plus lourd à apprendre (modules, RxJS).  
- **Lit** : léger, mais sans routeur ni gestion d'état officiels.

## Conséquences

- (+) Prise en main rapide ; l'interface se met à jour seule à l'arrivée des événements WebSocket grâce à la réactivité.  
- (+) Servi derrière Traefik (ADR-0009), sur la même origine que l'API : le front appelle l'API par des URL relatives.
- (−) Deux langages dans l'équipe : Python pour le back (ADR-0004), TypeScript pour le front.
