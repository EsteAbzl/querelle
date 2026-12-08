[← Contrat d'API](README.md)

# realtime-gateway

> 🚧 **Brouillon**

> ⚠️ Incohérences non tranchées (événement de suppression) — voir [arc42 §11.2](../arc42/arc42-draft.md#112-points-ouverts).

Ne stocke rien : il garde les connexions WebSocket et pousse les événements aux clients.

| Méthode | Route | Remarque |
| --- | --- | --- |
| WS | `/ws` | — |
| POST | `/internal/events` | Interne : appelé par message-service *(option : HTTP interne)* |

## Protocole WebSocket (`/ws`)

```jsonc
// client → serveur : 1er message obligatoire (sinon fermeture après 5 s)
{ "op": "auth", "token": "<access_token>" }
// client → serveur : s'abonner à un serveur (appartenance vérifiée)
{ "op": "subscribe", "server_id": "..." }
// serveur → client : événement poussé
{ "op": "event", "type": "message.created", "data": { ... } }
// serveur → client : suppression — message.deleted ⟷ pas d'événement
{ "op": "event", "type": "message.deleted", "data": { ... } }
```

Scénario de connexion / reconnexion : [arc42 §6.2](../arc42/arc42-draft.md#62-connexion--reconnexion-websocket-et-rattrapage).
