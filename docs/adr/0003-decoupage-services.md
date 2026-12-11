# ADR-0003 — Découpage en 4 services alignés sur les domaines

- **Statut** : Remplacée par [ADR-0012](0012-fusion-chat.md)  
- **Date** : 2026-12-03

> Conservée comme trace historique : community et message sont fusionnés dans le service chat (ADR-0012).

## Contexte

Il faut un découpage qui (1) démontre les principes microservices évalués (scalabilité indépendante, isolation des pannes, données privées par service) et (2) reste réalisable par 4 personnes en 12 jours.

Les charges sont très différentes : l'authentification est sollicitée rarement, l'écriture/lecture des messages très souvent, et les connexions WebSocket sont longues et nombreuses.

## Décision

| Service | Domaine | Pourquoi isolé |
| :---- | :---- | :---- |
| **auth** | Comptes, authentification | Données sensibles isolées. |
| **community** | Serveurs, membres, rôles, invitations, channels | Source de vérité des autorisations ; faible volume d'écriture. |
| **message** | Écriture, stockage, historique | Plus gros volume de données et d'écritures ; scalabilité et stockage propres. |
| **realtime** | Connexions WebSocket, diffusion | Profil de charge différent (connexions longues, mémoire) ; sans état ; se scale sur le nombre de connexions. |

Règles : chaque service possède sa base ; un service n'accède jamais à la base d'un autre ; communication par HTTP (synchrone) ou par événements (asynchrone).

## Alternatives

- **Monolithe**: plus simple pour un MVP, mais défait le principe du cours.  
- **Découpage plus fin** (users, servers, channels, invites séparés) : trop d'appels inter-services pour des domaines fortement liés ; « microservices nanoscopiques ».  
- **Fusion message \+ realtime** : moins de pièces, mais on ne pourrait pas scaler les connexions indépendamment des écritures.

## Conséquences

- (+) Chaque service peut être réparti entre les membres de l'équipe.  
- (−) message et realtime dépendent de community pour les autorisations → cache \+ timeouts (arc42 §8.3).  
- (−) Pas de jointure entre utilisateurs et messages : le front ou message doit résoudre les pseudos (dénormaliser `author_username` dans le message est une option à trancher).  
- Nouveaux domaines conçus (événements/rendez-vous, classement, notifications) \= **nouveaux services** branchés sur les événements, sans modifier les existants.