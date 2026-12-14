# Documentation — Querelle

Ordre de lecture conseillé :

1. [Architecture (arc42)](arc42/arc42-draft.md) — objectifs, contexte, vues, concepts, risques.
2. [Contrat d'API](api/README.md) — routes par service et protocole WebSocket (pour le front).
3. [Décisions d'architecture (ADR)](adr/README.md) — pourquoi chaque choix a été fait.

Les diagrammes sont de trois types :

- [Mermaid](https://mermaid.js.org/) : écrits directement dans les pages (arc42 : contexte, briques, modèle de données, séquences, déploiement) ;
- [draw.io](https://www.drawio.com/) : fichiers `.drawio.svg` dans [images/](images/), éditables avec diagrams.net ou l'extension VS Code Draw.io Integration — cas d'utilisation (arc42 §3.3), C4 ([c4/](c4/c4.md)), bête à cornes et pieuvres ([needs/](needs/needs.md)) ;
- [BPMN](https://www.bpmn.org/) : fichiers `.bpmn` dans [bpmn/](bpmn/bpmn.md), éditables avec bpmn.io — processus de connexion et de session d'auth.

## Brouillons 🚧

- [arc42 §3 Contexte et périmètre](arc42/arc42-draft.md#3-contexte-et-périmètre)
- [arc42 §4 Stratégie de solution](arc42/arc42-draft.md#4-stratégie-de-solution)
- [arc42 §5 Vue en briques](arc42/arc42-draft.md#5-vue-en-briques-containers)
- [arc42 §6 Vue d'exécution](arc42/arc42-draft.md#6-vue-dexécution-scénarios-clés)
- [arc42 §7 Déploiement](arc42/arc42-draft.md#7-vue-de-déploiement)
- [arc42 §8 Concepts transverses](arc42/arc42-draft.md#8-concepts-transverses)
- [Contrat d'API](api/README.md) (tous les fichiers sauf [auth](api/auth.md))

## Points ouverts ⚠️

Les incohérences connues entre les documents sont listées, sans être tranchées, dans [arc42 §11.2 — Points ouverts](arc42/arc42-draft.md#112-points-ouverts). Les documents concernés y renvoient par un lien ⚠️.

Les options non tranchées sont écrites sur place, séparées par ⟷.

Quand un point est tranché :

1. Dans chaque emplacement listé en §11.2, garder l'option choisie et supprimer `⟷ …`.
2. Retirer les étiquettes *(option : …)*, ou supprimer le contenu si l'option a été écartée.
3. Supprimer la ligne en §11.2 et les liens ⚠️ qui y renvoient.
4. Retirer le bandeau 🚧 d'un document quand il n'est plus un brouillon.
