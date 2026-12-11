# ADR-0013 — HTTPS / WSS terminés par Traefik

- **Statut** : Proposée  
- **Date** : 2026-12-11

## Contexte

Le cookie de refresh est `Secure` (ADR-0008) et Google refuse les `redirect_uri` en `http://`, sauf sur `localhost`. Sans TLS, l'application ne fonctionnerait donc que par `localhost`, et les tokens circuleraient en clair hors de la machine.

## Décision

- **Traefik termine TLS** (ADR-0009). Il publie le port 443 (HTTPS et WSS) et le port 80, qui redirige vers 443. Les services restent en HTTP sur le réseau Docker interne.
- **En local** : certificat auto-signé généré par Traefik. Le navigateur affiche un avertissement au premier accès à `https://localhost`, à accepter une fois.
- **Une fois hébergé** : certificat Let's Encrypt obtenu et renouvelé par Traefik, dans un `docker-compose.prod.yml`. Il faut un nom de domaine. Aucun service n'est modifié.

## Alternatives

- **HTTP sur localhost** : rien à configurer, mais ne fonctionne que sur la machine qui lance le projet, et TLS n'est testé qu'au moment d'héberger.
- **mkcert** : pas d'avertissement, mais chaque personne qui lance le projet doit l'installer.

## Conséquences

- (+) HTTPS et WSS testés dès le développement ; héberger ne demande que de changer de certificat.
- (−) Avertissement du navigateur en local.
- (−) Le trafic interne reste en clair : acceptable sur une seule machine.
