[← Documentation](../README.md)

# Processus BPMN

Fichiers `.bpmn` (BPMN 2.0), éditables avec [bpmn.io](https://demo.bpmn.io/) ou Camunda Modeler ; les images sont exportées dans [images/](../images/). Après une modification, réexporter le SVG (bpmn.io : *Download as SVG*).

## auth : connexion

[auth-connexion.bpmn](auth-connexion.bpmn)

![Processus de connexion](../images/bpmn-auth-connexion.svg)

- Au chargement, le front tente `POST /refresh` : avec une session valide, l'utilisateur ne repasse pas par la connexion.
- Google ne voit que le navigateur et auth : le front ne reçoit jamais de jeton Google. auth vérifie l'`id_token` (signature, émetteur, destinataire, expiration, `nonce`) avant de créer le compte.
- La connexion de démo (`AUTH_DEMO_LOGIN=true`, développement uniquement) n'est pas représentée : elle remplace tout le passage par Google par la création d'un compte sans pseudo.
- Le pseudo est demandé tant qu'il n'est pas choisi ; 409 s'il est déjà pris.

Routes : [contrat d'auth](../api/auth.md). Séquence détaillée : [arc42 §6.3](../arc42/arc42-draft.md#63-authentification-connexion-google).

## auth : renouvellement et déconnexion

[auth-session.bpmn](auth-session.bpmn)

![Processus de renouvellement et de déconnexion](../images/bpmn-auth-session.svg)

- Chaque refresh token ne sert qu'une fois (rotation) ; la ligne est verrouillée pendant l'échange, pour que deux requêtes simultanées ne l'utilisent pas toutes les deux.
- Pendant 10 s, l'ancien token donne encore un access token, sans nouveau cookie : plusieurs onglets peuvent renouveler en même temps.
- Au-delà, sa réutilisation est traitée comme un vol : toute la session (la famille) est révoquée ([ADR-0008](../adr/0008-authentification-jwt.md)).
- La déconnexion ne ferme que la session de ce navigateur ; l'access token en cours reste valable jusqu'à son expiration (15 min au plus).
