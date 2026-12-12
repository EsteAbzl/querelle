<script setup lang="ts">
import { computed, useId } from 'vue'

// Other attributes (type, autocomplete, maxlength…) go to the <input>, not the wrapper.
defineOptions({ inheritAttrs: false })

const model = defineModel<string>({ required: true })
const props = defineProps<{
  label: string
  hint?: string
  error?: string
}>()

const id = useId()
const hintId = `${id}-hint`
const errorId = `${id}-error`
const describedBy = computed(
  () => [props.hint && hintId, props.error && errorId].filter(Boolean).join(' ') || undefined,
)
</script>

<template>
  <div class="base-input">
    <label :for="id">{{ label }}</label>
    <input
      :id
      v-model="model"
      v-bind="$attrs"
      :aria-invalid="error ? true : undefined"
      :aria-describedby="describedBy"
    />
    <p v-if="hint" :id="hintId" class="hint">{{ hint }}</p>
    <p v-if="error" :id="errorId" class="error" role="alert">{{ error }}</p>
  </div>
</template>

<style scoped>
.base-input {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

label {
  font-weight: 500;
}

input {
  font: inherit;
  color: inherit;
  background: var(--bg);
  padding: 8px var(--gap);
  border: var(--border);
  border-radius: var(--radius);
}

input[aria-invalid='true'] {
  border-color: var(--danger);
}

.hint {
  color: var(--fg-muted);
  font-size: 0.875rem;
}

.error {
  color: var(--danger);
  font-size: 0.875rem;
}
</style>
