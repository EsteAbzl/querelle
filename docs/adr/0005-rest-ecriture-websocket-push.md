# ADR-0005 — REST pour les commandes, WebSocket pour la diffusion

- **Statut** : Proposée  
- **Date** : 2026-12-09  
- **Amendée** : 2026-12-11 (ADR-0012 : message est fusionné dans chat)

## Contexte

Les clients doivent envoyer des messages et recevoir ceux des autres en temps réel. On pourrait tout faire passer par la WebSocket (comme Socket.IO) ou séparer les responsabilités.

## Décision

- Toute écriture et toute lecture passe par REST (envoi de message, historique, création de channel…).  
- La WebSocket sert à recevoir les événements. Le client n'y envoie que des messages de contrôle (authentification, abonnement), jamais de message métier.

## Alternatives

- **Tout en WebSocket** : latence d'envoi un peu plus faible, mais il faut réimplémenter dans le protocole WS ce que HTTP fournit gratuitement (codes d'erreur, validation, idempotence, OpenAPI, cache), et la gateway devient avec état et liée à la base de messages.  
- **Server-Sent Events (SSE)** : plus simple, reconnexion automatique intégrée, mais unidirectionnel ; `EventSource` ne permet pas d'envoyer d'en-tête d'authentification (token dans l'URL ou en cookie), et en HTTP/1.1 le navigateur limite à 6 connexions par origine, tous onglets confondus.  
- **Long polling** : coûteux à grande échelle.

## Conséquences

- (+) realtime est **sans état** et sans base : scalabilité et reprise après panne triviales.  
- (+) chat est un service HTTP classique, facile à tester.  
- (+) Le canal étant bidirectionnel, il pourrait servir plus tard à des événements éphémères (ex. présence, frappe), jamais à des messages métier persistés.  
- (−) Deux canaux à gérer côté front (client HTTP \+ client WS).  
- (−) L'émetteur reçoit son propre message deux fois (réponse 201 \+ événement) → dédoublonnage par `id` côté front.
