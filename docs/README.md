# Documentation — Querelle

Ordre de lecture conseillé :

1. [Architecture (arc42)](arc42/arc42.md) — objectifs, contexte, vues, concepts, fonctionnalités conçues, risques.
2. [Contrat d'API](api/README.md) — routes par service et protocole WebSocket (pour le front).
3. [Décisions d'architecture (ADR)](adr/README.md) — pourquoi chaque choix a été fait.

Pour aller plus loin :

- [Diagrammes C4](c4/c4.md) — contexte et containers, en vue simplifiée et détaillée ;
- [Recherche des besoins](needs/needs.md) — bête à cornes et diagrammes pieuvre ;
- [User stories](user-stories-use-cases/user-stories.md) et [cas d'utilisation](user-stories-use-cases/use-cases.md) ;
- [Maquette de la page principale](wireframe/main-page.drawio.svg).

## Diagrammes

- [draw.io](https://www.drawio.com/) : fichiers `.drawio.svg`, éditables avec diagrams.net ou l'extension VS Code Draw.io Integration. Chacun est rangé avec la page qui l'utilise : [c4/](c4/c4.md) (contexte, containers), [arc42/](arc42/arc42.md) (déploiement), [user-stories-use-cases/](user-stories-use-cases/use-cases.md) (cas d'utilisation), [needs/](needs/needs.md) (bête à cornes, pieuvres), [bpmn/](bpmn/) (envoi d'un message, ouverture d'un serveur, exclusion d'un membre) et [wireframe/](wireframe/main-page.drawio.svg).
- [BPMN](https://www.bpmn.org/) : les processus de connexion et de session d'auth sont des exports SVG faits avec bpmn.io, dans [bpmn/](bpmn/).
- [Mermaid](https://mermaid.js.org/) : écrits directement dans l'arc42 pour le modèle de données (§5.2) et les diagrammes de séquence (§6.1, §6.3).
