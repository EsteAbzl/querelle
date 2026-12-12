<script setup lang="ts">
withDefaults(
  defineProps<{
    variant?: 'primary' | 'secondary' | 'ghost' | 'danger'
    type?: 'button' | 'submit' | 'reset'
    /** Square button holding only an icon: give it an aria-label. */
    icon?: boolean
    loading?: boolean
    disabled?: boolean
  }>(),
  { variant: 'secondary', type: 'button', icon: false, loading: false, disabled: false },
)
</script>

<template>
  <button
    :type
    class="base-button"
    :class="[variant, { icon }]"
    :disabled="disabled || loading"
    :aria-busy="loading || undefined"
  >
    <slot />
  </button>
</template>

<style scoped>
.base-button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 8px 14px;
  border: 1px solid transparent;
  border-radius: var(--radius);
  font-weight: 500;
}

.icon {
  padding: 6px;
}

.primary {
  background: var(--accent);
  color: var(--accent-fg);
}

.secondary {
  background: var(--bg-muted);
  border: var(--border);
}

.ghost:hover:not(:disabled) {
  background: var(--bg-muted);
}

.danger {
  background: var(--danger);
  color: var(--accent-fg);
}

.base-button:disabled {
  opacity: 0.4;
  cursor: default;
}

.base-button[aria-busy='true'] {
  cursor: progress;
}
</style>
