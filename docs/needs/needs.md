# Recherche des besoins

- Le sujet : Une application de messagerie communautaire 
- Nôtre contexte : Une application faite pour les hooligans, les voyoux qui veullent plus de coordination et de discussion

## Pourquoi ce système existe-t-il ? bête à corne 

![bête à corne](../images/bete-a-corne.drawio.svg)

**Pourquoi le besoin éxiste ?**

- La distance empêche les échanges de vive voix.
- Les personnes peuvent être indisponnibles, si elles travaillent, dorment, etc.

**Qu'est-ce qui pourrait le changer le besoin ?**

- Appels téléphoniques, group chat, mails
- Le groupe s'organise à l'avance

**Qu'est-ce qui pourrait l'arrêter ?**

- Le groupe se dissout 
 
 ## Avec qui interagit-il, sous quelles contraintes ? Pieuvre 
Fonctions Principales : 

![diagramme pieuvre FP](../images/pieuvre-fp.drawio.svg)

Fonction de Contrainte : 

![diagramm pieuvre FC](../images/pieuvre-fc.drawio.svg)


// à enlever
//old
- FP1 User         : Permettre la communication entre plusieurs hooligans

- FC1 Sécurité     : Données personnelles protégés, sécurité des comptes, communications.
- FC2 Plateforme   : Utilisation sur un navigateur web.
- FC3 Opérations   : Application disponible sans intéruptions, diagnosticable.
- FC4 Canaux       : S'adresser sur des canaux divers : différents groupes, seul à seul, etc
- FC5 Temps Réel   : Communications fluides, latence très faible.
- FC6 Historique   : Persistance des messages.
- FC7 Organisation : Le système doit être organisé, modéré

//new
- FP1 : Communication avec les autres user
- FP2 : Met en place et modère les espaces d'échanges
- FP3 : Authentifie les user

- FC1 : Reste utilisable si le sytème d'authentification est down
- FC2 : RGPD, transmissions chiffrées 
- FC3 : Utilisable sur le web pour être supporté par la pluspart des appareils
- FC4 : Diagnostiqué, mis à jour, et stoppé sans ressenti utilisateur

### Caractéristiques des fonctions 
|Fonction |Critère d'évaluation |Niveau | Flexibilité|
|--- |--- |--- | ---|
|FP1 Communication|Délais entre l'envoi et la reception d'un message|<1s|basse|
|FP1 Communication|Duplication de messages|-|-|
|FP1 Communication|Ordonnancement temporelle des messages|-|-|
|FP2 Organisation|Délais de mise en effet des changements|<10s|moyenne|
|FP2 Organisation|Duplication des changements|-|-|
|FP2 Organisation|Changements non appliqués|-|-|
|FP3 Authentification|Temps de réponse|<5s|basse|
|FC1 Authentification lente/indisponible|Latence|<10s|moyenne|
|FC2 Réglementation|Données cryptées|-|-|
|FC3 Intércompatibilité|Application web|-|-|
|FC4 Opérabilité|up time|99%|haute|
