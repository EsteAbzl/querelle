# Recherche des besoins

- Le sujet : Une application de messagerie communautaire 
- Notre contexte : Une application faite pour les hooligans, les voyous qui veulent plus de coordination et de discussion

## Pourquoi ce système existe-t-il ? bête à corne 

![bête à corne](../images/bete-a-corne.drawio.svg)

**Pourquoi le besoin existe ?**

- La distance empêche les échanges de vive voix.
- Les personnes peuvent être indisponibles, si elles travaillent, dorment, etc.

**Qu'est-ce qui pourrait le changer le besoin ?**

- Appels téléphoniques, group chat, mails
- Le groupe s'organise à l'avance

**Qu'est-ce qui pourrait l'arrêter ?**

- Le groupe se dissout 
 
 ## Avec qui interagit-il, sous quelles contraintes ? Pieuvre 
Fonctions Principales : 

![diagramme pieuvre FP](../images/pieuvre-fp.drawio.svg)

Fonction de Contrainte : 

![diagramme pieuvre FC](../images/pieuvre-fc.drawio.svg)

### Caractéristiques des fonctions 
|Fonction |Critère d'évaluation |Niveau | Flexibilité|
|--- |--- |--- | ---|
|FP1 Communication|Délais entre l'envoi et la réception d'un message|<1s|basse|
|FP1 Communication|Duplication de messages|-|-|
|FP1 Communication|Ordonnancement temporel des messages|-|-|
|FP2 Organisation|Délais de mise en effet des changements|<10s|moyenne|
|FP2 Organisation|Duplication des changements|-|-|
|FP2 Organisation|Changements non appliqués|-|-|
|FP3 Authentification|Temps de réponse|<5s|basse|
|FC1 Authentification lente/indisponible|Latence|<10s|moyenne|
|FC2 Réglementation|Minimisation des données personnelles (RGPD) : seuls l'identifiant Google et le pseudo sont stockés|-|-|
|FC2 Réglementation|Communication sécurisées|-|-|
|FC3 Intércompatibilité|Application web|-|-|
|FC4 Opérabilité|up time|99%|haute|
