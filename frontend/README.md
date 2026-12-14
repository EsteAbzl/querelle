# Querelle — Frontend

Vue 3 + TypeScript + Vite + Pinia + Vue Router.

```bash
npm install
npm run dev
npm run build
```

Au premier accès, connectez-vous avec Google ou en mode démo, puis choisissez
un pseudo (3 à 32 caractères : lettres, chiffres, `_` ou `-`). Le parcours de
connexion et la session utilisent les routes `/api/auth` décrites dans
[`../docs/api/auth.md`](../docs/api/auth.md). En développement, Vite relaie ces
routes vers `DEV_AUTH_URL` (par défaut `http://localhost:8001`).

Le bouton de connexion démo nécessite `AUTH_DEMO_LOGIN=true` côté service
d'authentification.

Le menu utilisateur permet de modifier le pseudo, de choisir le thème
(système, clair ou sombre) et de se déconnecter. La préférence de thème est
mémorisée dans le navigateur.

Le sélecteur de serveurs liste les serveurs rejoints et permet d’en créer un,
d’en rejoindre un avec un code, de générer un lien d’invitation (`/invite/:code`)
ou de quitter le serveur actif. Quitter en tant qu’admin supprime le serveur et
ses données ; une confirmation l’indique avant l’action. Ces opérations utilisent
les API réelles du service chat.

Les admins peuvent aussi ajouter ou renommer les channels et exclure un membre
depuis la liste des membres. Les contrôles d’administration ne sont pas affichés
aux membres ordinaires.

Dans un channel, les membres peuvent envoyer des messages ; Entrée envoie et
Maj+Entrée insère un saut de ligne. En remontant l’historique, les messages
précédents sont chargés. L’auteur d’un message ou un admin peut le supprimer.
Ces actions utilisent les API du service chat.

L’interface se met à jour seule : une WebSocket (`/ws`, relayée en développement
vers `DEV_REALTIME_URL`, par défaut `http://localhost:8004`) reçoit les messages,
channels et membres du serveur affiché. L’en-tête du channel indique l’état de la connexion
(« Connecté » ou « Reconnexion… »). Après une coupure, le front se reconnecte
avec un délai croissant (1 s à 30 s), puis récupère les messages manqués par
l’historique. Un membre exclu, ou dont le serveur est supprimé, en est prévenu et
le serveur disparaît de sa liste. Protocole : [`../docs/api/realtime.md`](../docs/api/realtime.md).

Pour prévisualiser le chat avec les fixtures de `src/mocks/data.ts`, ajouter
`VITE_USE_MOCKS=true` dans `frontend/.env`, puis redémarrer Vite. La connexion
reste réelle ; seuls les serveurs, channels, membres et messages sont simulés.
Le mode est en lecture seule, sans WebSocket, ignoré lors d'un build de
production, et indiqué explicitement dans le header.
