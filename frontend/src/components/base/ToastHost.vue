<script setup lang="ts">
import { useUiStore } from '../../stores/ui'

const ui = useUiStore()
</script>

<template>
  <div class="toast-host" role="status" aria-live="polite">
    <div v-for="toast in ui.toasts" :key="toast.id" class="toast" :class="toast.kind">
      <span>{{ toast.text }}</span>
      <button type="button" class="close" aria-label="Fermer" @click="ui.dismiss(toast.id)">
        ×
      </button>
    </div>
  </div>
</template>

<style scoped>
.toast-host {
  position: fixed;
  right: calc(var(--gap) * 2);
  bottom: calc(var(--gap) * 2);
  z-index: 100;
  display: flex;
  flex-direction: column;
  gap: var(--gap);
  max-width: min(360px, calc(100vw - var(--gap) * 4));
}

.toast {
  display: flex;
  align-items: flex-start;
  gap: var(--gap);
  padding: 10px 12px;
  border: var(--border);
  border-left: 4px solid var(--accent);
  border-radius: var(--radius);
  background: var(--bg);
  color: var(--fg);
  box-shadow: 0 4px 12px rgb(0 0 0 / 0.15);
}

.toast.error {
  border-left-color: var(--danger);
}

.toast span {
  flex: 1;
}

.close {
  border: none;
  background: none;
  color: var(--fg-muted);
  font-size: 1.2rem;
  line-height: 1;
  cursor: pointer;
}

.close:focus-visible {
  outline: var(--focus-ring);
}
</style>
