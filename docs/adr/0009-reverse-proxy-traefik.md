# ADR-0009 — Traefik comme point d'entrée unique

- **Statut** : Proposée  
- **Date** : 2026-12-09

## Contexte

Le front ne doit connaître qu'une seule adresse. Il faut router chaque route publique vers le bon service, répartir la charge entre plusieurs instances (en cible), faire passer les WebSocket, et ne pas exposer les routes `/internal/*`.

Sans point d'entrée commun, chaque service est une origine différente : il faudrait configurer CORS avec credentials sur chaque service pour le cookie de refresh (ADR-0008).

## Décision

**Traefik** en reverse proxy, configuré par labels Docker dans `docker-compose.yml`, sans fichier de configuration séparé. C'est le seul conteneur dont le port est publié ; le front passe aussi par lui, donc le front et l'API ont la même origine.

| Route | Service |
| :---- | :---- |
| `/api/auth/*` | auth |
| `/api/servers/{sid}/channels/{id}/messages`, `/api/messages/*` | message (règle prioritaire sur la suivante) |
| `/api/servers/*`, `/api/invites/*`, `/api/channels/{id}` | community |
| `/ws` | realtime |
| `/` (tout le reste) | front (fichiers statiques) |
| `/internal/*` | **non routé** (réseau Docker interne uniquement) |

- Traefik répartit les requêtes d'un service entre ses instances, sans session collante : les services sont sans état côté connexion, et chaque instance de realtime reçoit par Redis Pub/Sub les événements publiés par n'importe quelle instance de message (ADR-0006). Dans le MVP, chaque service n'a qu'une instance (realtime compris) ; plusieurs en cible.
- Traefik applique un rate limiting par IP. **Il ne vérifie pas les JWT** : chaque service le fait (ADR-0008) ; le proxy ne porte pas de logique métier.
- Traefik ne génère pas de `request_id` : chaque service le crée s'il est absent et le propage (arc42 §8.2).
- TLS (HTTPS / WSS) n'est pas tranché ici : voir le point ouvert HTTPS / WSS (arc42 §11.2). Traefik est l'endroit où le terminer.

## Alternatives

- **Nginx comme reverse proxy** (le conteneur front utilise nginx seulement pour servir ses fichiers statiques, ADR-0011) : très répandu, performant ; configuration statique, les noms des services sont résolus au démarrage : une nouvelle instance (`--scale`) n'est pas prise en compte sans recharger la configuration, et un service absent au démarrage empêche nginx de démarrer.  
- **API Gateway applicative (Kong, gateway maison en FastAPI)** : permettrait d'agréger des appels ou de centraliser l'auth, mais ajoute un service à développer et un point de passage chargé.  
- **Pas de proxy, CORS sur chaque service** : le front devrait connaître toutes les adresses ; CORS avec credentials sur chaque service ; pas de répartition de charge.

## Conséquences

- (+) En cible, ajouter une instance (`docker compose up --scale realtime=3`) ne demande aucune configuration de Traefik ; non démontré dans le MVP, qui n'a qu'une instance de realtime.  
- (+) Une seule origine : pas de CORS avec credentials à configurer, contrairement à l'accès direct ; le cookie de refresh (`SameSite=Strict; Path=/api/auth`) est envoyé sans configuration particulière.  
- (+) Traefik peut exposer ses propres métriques Prometheus (trafic et erreurs à l'entrée), utiles si la supervision est livrée (arc42 §8.2).  
- (−) Traefik lit le socket Docker (`/var/run/docker.sock`, monté en lecture seule) pour découvrir les conteneurs : accès sensible à l'hôte, à ne pas reproduire en production.  
- (−) Le conflit de préfixe `/api/servers` entre message et community impose une priorité explicite entre les deux règles.  
- (−) Derrière Docker Desktop, toutes les requêtes peuvent sembler venir de la même IP : le rate limiting par IP devient alors global.  
- (−) Point de passage unique : en cible, plusieurs instances derrière un load balancer du fournisseur cloud ou un Ingress Kubernetes.
