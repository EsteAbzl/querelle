<script setup lang="ts">
// Loading, error and empty states of a list. Shows the default slot otherwise.

import BaseButton from './BaseButton.vue'

withDefaults(
  defineProps<{
    loading?: boolean
    /** Message to show; the retry button emits `retry`. */
    error?: string | null
    /** Shown when not loading, no error, and `empty` is true. */
    emptyText?: string
    empty?: boolean
    /** Number of skeleton lines while loading. */
    lines?: number
    label?: string
  }>(),
  { loading: false, error: null, emptyText: '', empty: false, lines: 3, label: 'Chargement' },
)
defineEmits<{ retry: [] }>()
</script>

<template>
  <div v-if="loading" class="skeleton" aria-busy="true" :aria-label="label">
    <span v-for="n in lines" :key="n" class="line" />
  </div>
  <div v-else-if="error" class="error" role="alert">
    <p>{{ error }}</p>
    <BaseButton @click="$emit('retry')">Réessayer</BaseButton>
  </div>
  <p v-else-if="empty" class="empty">{{ emptyText }}</p>
  <slot v-else />
</template>

<style scoped>
.skeleton {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: var(--gap);
}

.line {
  height: 14px;
  border-radius: var(--radius);
  background: linear-gradient(90deg, #e4e4e7 25%, #f0f0f2 50%, #e4e4e7 75%);
  background-size: 200% 100%;
  animation: shimmer 1.2s linear infinite;
}

.line:nth-child(3n + 2) {
  width: 70%;
}

.line:nth-child(3n) {
  width: 85%;
}

@keyframes shimmer {
  to {
    background-position: -200% 0;
  }
}

@media (prefers-reduced-motion: reduce) {
  .line {
    animation: none;
  }
}

.error,
.empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--gap);
  margin: auto;
  padding: var(--gap);
  text-align: center;
  color: var(--fg-muted);
}

.error {
  color: var(--danger);
}
</style>
