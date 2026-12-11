# ADR-0008 — Connexion Google, JWT RS256 court + refresh token rotatif

- **Statut** : Acceptée
- **Date** : 2026-12-09
- **Amendée** : 2026-12-11 (ADR-0012 : rôles vérifiés par chat)

## Contexte

Il faut savoir qui est l'utilisateur sans que l'équipe gère de mots de passe en 12 jours. Ensuite, chaque requête (et chaque connexion WebSocket) doit être authentifiée par chaque service ; appeler auth à chaque requête en ferait un goulot et un point de panne unique. Les utilisateurs veulent rester connectés (AUTH-02) et pouvoir se déconnecter (AUTH-03).

## Décision

**Connexion : Google**

- Connexion avec Google (OAuth 2.0 / OpenID Connect, paramètre `state` contre le CSRF). Google vérifie l'identité ; Querelle ne voit jamais de mot de passe.
- auth ne stocke que l'identifiant Google (`google_sub`) et le pseudo choisi à la 1re connexion.
- **Connexion de démo** pour tester sans compte Google : `POST /api/auth/demo/login` crée un compte de démo (`google_sub` = `demo:<uuid>`). Active seulement si `AUTH_DEMO_LOGIN=true` (désactivée par défaut, jamais en production).

**Ensuite : jetons propres à Querelle** (Google n'intervient plus)

- auth émet un **access token JWT signé en RS256**, durée **15 min**, claims : `iss`, `aud`, `sub` (user_id), `username`, `exp`, `iat`, `jti`. `username` est vide tant que le pseudo n'est pas choisi ; le front appelle `/api/auth/refresh` juste après l'avoir choisi pour obtenir un token à jour.
- Les autres services vérifient la signature, `iss`, `aud` et `exp` **localement** avec la clé publique exposée par `/api/auth/.well-known/jwks.json` (mise en cache, rotation de clé via `kid`). Ce code de vérification, identique partout, est placé dans `libs/common` (ADR-0002).
- **Refresh token** opaque, aléatoire, durée 7 jours, stocké **haché** en base, dans un cookie `HttpOnly; Secure; SameSite=Strict; Path=/api/auth`. **Rotation** à chaque utilisation ; réutilisation d'un token déjà utilisé ⇒ révocation de toute la session (détection de vol), sauf dans les 10 s qui suivent sa rotation (plusieurs onglets). La déconnexion révoque la session.
- Le front garde l'access token **en mémoire uniquement** (jamais dans `localStorage`) et appelle `/api/auth/refresh` au rechargement de la page.
- Les **rôles dans un serveur ne sont pas dans le JWT** : ils changent souvent et dépendent du serveur → vérifiés par chat (et par realtime auprès de chat).
- WebSocket : token envoyé dans le premier message `{op: "auth"}` ; la gateway ferme la connexion à l'expiration si le client n'a pas renvoyé un token frais. Chaque renvoi est une nouvelle authentification : la revérification d'appartenance d'ADR-0006 a donc lieu au moins toutes les 15 min.

## Alternatives

- **Pseudo + mot de passe gérés par auth** : pas de dépendance externe, mais hachage, politique de mot de passe et réinitialisation à coder et sécuriser.
- **Sessions en base / Redis** : révocation immédiate, mais un appel par requête sur un stockage central.
- **HS256 (secret partagé)** : plus simple, mais chaque service pourrait **émettre** des tokens ; une fuite compromet tout.
- **Fournisseur d'identité qui émet lui-même les JWT (Keycloak)** : standard en entreprise, mais un service lourd de plus pour le MVP. Évolution possible sans toucher aux autres services (ils vérifient toujours un JWT).

## Conséquences

- (+) Aucun mot de passe stocké ; aucun appel à auth ni à Google sur le chemin critique.
- (−) Dépendance à Google pour se connecter (pas pour utiliser l'app tant que le refresh token est valide) ; il faut créer un client OAuth. La connexion de démo permet de tester sans.
- (−) Un access token volé reste valide jusqu'à 15 min (pas de révocation immédiate) — accepté, durée courte.
- (−) Gestion de la clé privée : uniquement dans auth, fournie par variable d'env / secret, jamais commitée.
