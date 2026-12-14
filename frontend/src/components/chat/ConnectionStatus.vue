<script setup lang="ts">
// State of the WebSocket, next to the channel name: the conversation only
// updates by itself while connected.

import { computed } from 'vue'
import { useRealtimeStore } from '../../stores/realtime'

const realtime = useRealtimeStore()

const label = computed(() => {
  switch (realtime.status) {
    case 'connected':
      return 'Connecté'
    case 'connecting':
      return 'Connexion…'
    case 'reconnecting':
      return 'Reconnexion…'
    default:
      return ''
  }
})
</script>

<template>
  <span
    v-if="realtime.status !== 'idle'"
    class="connection-status"
    :class="realtime.status"
    role="status"
    aria-live="polite"
    :title="
      realtime.status === 'reconnecting'
        ? 'Les nouveaux messages arriveront après la reconnexion.'
        : 'Temps réel'
    "
  >
    <span class="dot" aria-hidden="true" />
    {{ label }}
  </span>
</template>

<style scoped>
.connection-status {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 8px;
  border-radius: 999px;
  color: var(--fg-muted);
  font-size: 0.8rem;
}

.dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #1e8e3e;
}

.connecting .dot,
.reconnecting .dot {
  background: #e37400;
  animation: pulse 1.2s ease-in-out infinite;
}

.reconnecting {
  background: var(--bg-muted);
  color: var(--fg);
}

@keyframes pulse {
  50% {
    opacity: 0.3;
  }
}

@media (prefers-reduced-motion: reduce) {
  .dot {
    animation: none !important;
  }
}
</style>
