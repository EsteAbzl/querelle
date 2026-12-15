# Use Cases

Les fonctionnalités de l'application, décrites cas par cas. Le diagramme de cas d'utilisation est dans l'[arc42 §3.3](../arc42/arc42.md#33-cas-dutilisation).

## UC-01 - Authentification sécurisée OAuth2

### Objectif
Garantir un accès sécurisé à l'application 

### Flux principal
1. L'utilisateur contacte l'application
2. Le système remarque qu'il n'est pas authentifié
3. Le système transmet la tache d'authentification au service d'auth (google OAuth2)
4. Le service d'auth authentifie l'utilisateur et lui partage un JWT

### Résultat attendu
L'utilisateur est authentifié

## UC-02 - Création de profil 

### Objectif
Permetre à l'utilisateur d'avoir un profil sur l'application 

### Flux principal 
1. L'utilisateur partages ses informations 
2. Le système les enregistre et les lui associe 

### Sésultat attendu 
L'utilisateur possède un profil sur l'application


