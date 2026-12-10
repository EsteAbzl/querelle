# User stories 

## Users 
| Appellation | Description |
|---|---|
| Visiteur / unauthenticated user | N'est pas connecté à l'application |  
| Membre / User lambda | Utilisateur connecté à son compte de l'application | 
| Admin serveur | Administrateur et modérateur d'un serveur | 



## User Stories 

### Authentification

| ID | Story | Décision | Fonction |
|---|---|---|---|
| AUTH-01 | En tant que visiteur, je veux me connecter à mon compte de manière sécurisée. | MVP | Sécurité |
| AUTH-02 | En tant que membre, je veux rester connecté / me reconnecter automatiquement. | MVP | Sécurité, Plateforme |
| AUTH-03 | En tant que membre, je veux me déconnecter de mon compte. | MVP | Sécurité |
| AUTH-04 | En tant que membre, je veux modifier mes informations de connexion. | MVP | Sécurité |

### Compte

| ID | Story | Décision | Fonction |
|---|---|---|---|
| ACC-01 | En tant que visiteur, je veux créer un compte. | MVP | Organisation |
| ACC-02 | En tant que membre, je veux modifier les informations liées à mon compte : pseudo, références, etc. | MVP | Organisation |

### Serveurs

| ID | Story | Décision | Fonction |
|---|---|---|---|
| SRV-01 | En tant que membre, je veux créer un serveur. | MVP | Organisation, canaux |
| SRV-02 | En tant qu’admin serveur, je veux supprimer un serveur. | Bonus | Organisation, canaux |
| SRV-03 | En tant que membre, je veux rejoindre un serveur. | MVP | Canaux |
| SRV-05 | En tant que membre, je veux voir la liste de mes serveurs. | MVP | Canaux |
| SRV-06 | En tant que membre, je veux voir les membres d’un serveur. | MVP | Canaux |
| SRV-04 | En tant que membre, je veux quitter un serveur. | MVP | Canaux |
| SRV-07 | En tant que membre, je veux inviter des gens sur un serveur. | Bonus | Canaux |
| MOD-01 | En tant qu'admin serveur, je veux exclure temporairement un membre. | MVP | Organisation |
| MOD-02 | En tant qu'admin serveur, je veux bannir définitivement un membre. | Bonus | Organisation |
| MOD-03 | En tant qu'admin serveur, je veux rendre muet temporairement un membre. | Bonus | Organisation |

### Channels

| ID | Story | Décision | Fonction |
|---|---|---|---|
| CH-01 | En tant qu'admin serveur, je veux ajouter un channel au serveur. | MVP | Organisation |
| CH-02 | En tant qu'admin serveur, je veux modifier un channel du serveur (sujet/nom, description, règles, etc.). | MVP | Organisation |
| CH-03 | En tant que membre, je veux voir la liste des channels d’un serveur. | MVP | Canaux |
| CH-04 | En tant qu'admin serveur, je veux supprimer un channel du serveur. | Bonus | Organisation |
| CH-05 | En tant que membre, je veux revenir au dernier message vu sur un channel. | Bonus | Historique |

### Messages

| ID | Story | Décision | Fonction |
|---|---|---|---|
| MSG-01 | En tant que membre, je veux écrire un message dans un channel. | MVP | Canaux |
| MSG-02 | En tant que membre, je veux modifier un message que j’ai écrit. | Bonus | Historique |
| MSG-03 | En tant que membre, je veux voir et remonter les anciens messages d'un channel. | MVP | Historique |
| MSG-04 | En tant que membre, je veux voir les nouveaux messages en temps réel dans un channel. | MVP | Temps réel |
| MSG-05 | En tant que membre, je veux supprimer un message que j’ai écrit. | MVP | Historique |
| MOD-04 | En tant qu'admin serveur, je veux supprimer n’importe quel message sur le serveur. | MVP | Organisation, Historique |
| MSG-06 | En tant que membre, je veux répondre à un message dans un channel. | Bonus | Canaux |
| MSG-07 | En tant que membre, je veux mentionner un membre du serveur dans mon message. | Bonus | Canaux |
| MSG-08 | En tant que membre, je veux que les messages me mentionnant soient mis en valeur dans un channel. | Bonus | Canaux |

### Notifications 

| ID | Story | Décision | Fonction |
|---|---|---|---|
| NOT-01 | En tant que membre, je veux consulter les notification de mention et retrouver le message original | Bonus | Temps réel |
