

Minimum Viable Product

Projet Architecture Microservice : Querelle

ABEHZELE Esteban  
CAPBLANCQ Sylvain  
CAZET-SUPERVIELLE Raphaël  
Année 2026-2027							     CHOSSON Clément

Table des matières

[**1\. Utilisateurs:	3**](#utilisateurs:)

[**2\. Tri:	3**](#tri:)

[2.1. Compte et authentification	3](#2.1.-compte-et-authentification)

[2.2. Serveurs	4](#2.2.-serveurs)

[2.3. Channels et messages	4](#2.3.-channels-et-messages)

[2.4. Mentions et messages privés	5](#2.4.-mentions-et-messages-privés)

[2.5. Admin système	5](#2.5.-admin-système)

[2.6. Hooligan	6](#2.6.-hooligan)

1. # Utilisateurs: {#utilisateurs:}

| Utilisateur | Rôle | Remarque |
| :---: | :---: | :---: |
| Membre (user lambda) | Utilise l’app pour discuter dans ses serveurs |  |
| Admin serveur  | Créateur/administrateur d’un serveur | C’est un rôle dans un serveur, pas un type de compte: un membre devient admin du serveur qu’il crée |
| Admin système | Exploite l’application | Ce n’est pas un utilisateur de l’application, ces stories sont servies par des outils d’observabilité mais pas par le front. |

2. # Tri: {#tri:}

   ## 2.1. Compte et authentification  {#2.1.-compte-et-authentification}

| ID | Story | Décision |
| :---: | :---: | :---: |
| AUTH-01 | En tant que visiteur, je veux créer un compte (pseudo \+ mot de passe). | MVP |
| AUTH-02 | En tant que membre, je veux me connecter avec pseudo/mdp. | MVP |
| AUTH-03 | En tant que membre, je veux rester connecté / me reconnecter automatiquement. | MVP |
| AUTH-04 | Je veux me déconnecter. | MVP |
| AUTH-05 | Je veux modifier mon mot de passe. | MVP |
| AUTH-06 | Je veux modifier mon nom affiché. | MVP |

## 2.2. Serveurs {#2.2.-serveurs}

| ID | Story | Décision |
| :---: | :---: | :---: |
| SRV-01 | En tant que membre, je veux créer un serveur. | MVP |
| SRV-02 | En tant que membre, je veux voir la liste de mes serveurs et de leurs membres. | MVP |
| SRV-03 | En tant que membre, je veux quitter un serveur. | MVP |
| SRV-04 | En tant que membre, je veux générer un lien/code d'invitation. | Bonus |
| SRV-05 | En tant que membre, je veux rejoindre un serveur avec un code. | MVP |

## 2.3. Channels et messages {#2.3.-channels-et-messages}

| ID | Story | Décision |
| :---: | :---: | :---: |
| CH-01 | En tant qu'admin serveur, je veux créer un channel. | MVP |
| CH-02 | En tant qu'admin serveur, je veux supprimer un channel. | Bonus |
| CH-03 | En tant qu'admin serveur, je veux renommer un channel. | MVP |
| MSG-01 | En tant que membre, je veux écrire un message dans un channel. | MVP |
| MSG-02 | En tant que membre, je veux voir les nouveaux messages en temps réel. | MVP |
| MSG-03 | En tant que membre, je veux lire l'historique d'un channel. | Bonus |
| MOD-01 | En tant qu'admin serveur, je veux supprimer un message de mon serveur. | MVP |
| MOD-02 | En tant qu'admin serveur, je veux exclure (kick) un membre. | MVP |
| MOD-03 | En tant qu'admin serveur, je veux bannir un membre. | Bonus |
| MOD-04 | En tant qu'admin serveur, je veux rendre muet temporairement un membre. | Bonus |

## 	2.4. Mentions et messages privés {#2.4.-mentions-et-messages-privés}

| ID | Story | Décision |
| :---: | :---: | :---: |
| MEN-01..03 | Mentionner quelqu'un / voir qui m'a mentionné / messages mis en valeur | Bonus |
| DM-01..04 | Amis, messages privés, lecture en direct | MVP |

## 	2.5. Admin système {#2.5.-admin-système}

| ID | Story | Décision |
| :---: | :---: | :---: |
| OPS-01 | Évaluer latence, trafic, erreurs | Bonus |
| OPS-02 | Évaluer la saturation | Bonus |
| OPS-03 | Voir les erreurs | Bonus |
| OPS-04 | Aperçu de l'état de la BDD | Bonus |
| OPS-05 | Vérifier qu'un service est vivant | Bonus |

	

## 2.6. Hooligan {#2.6.-hooligan}

| ID | Story | Décision |
| :---: | :---: | :---: |
| HOO-01 | Avoir un tag de clan (serveur \= crew, tag affiché à côté du pseudo) | Bonus |
| HOO-02 | Organisation d'événements / rendez-vous entre crews (date, lieu, participants, RSVP) | Bonus |
| HOO-03 | Classement des crews / niveau de puissance / stats de communauté | Bonus |
| HOO-04 | Pseudonymat respecté | Bonus |
| HOO-05 | Raids / sabotage / bouclier entre serveurs | Bonus |
| HOO-06 | Mini-jeux entre communautés, guerre de territoire | Bonus |
| HOO-07 | Événements caritatifs / points d'éthique | Bonus |

