<script setup lang="ts">
import { ref } from 'vue'
import BaseButton from '../base/BaseButton.vue'

defineProps<{ channelName: string }>()

const draft = ref('')
</script>

<template>
  <form class="message-input" @submit.prevent>
    <textarea
      v-model="draft"
      class="field"
      rows="1"
      :placeholder="`Message #${channelName}`"
      :aria-label="`Message #${channelName}`"
    />
    <BaseButton
      class="send"
      type="submit"
      variant="ghost"
      icon
      aria-label="Envoyer"
      :disabled="!draft.trim()"
    >
      <svg viewBox="0 0 24 24" width="24" height="24" aria-hidden="true">
        <path d="M3 11 21 3l-8 18-2-8-8-2Z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round" />
      </svg>
    </BaseButton>
  </form>
</template>

<style scoped>
.message-input {
  display: flex;
  align-items: center;
  gap: var(--gap);
  padding: var(--gap);
  border-top: var(--border);
}

.field {
  flex: 1;
  resize: none;
  font: inherit;
  padding: 8px var(--gap);
  border: var(--border);
  border-radius: var(--radius);
}

.send {
  color: var(--accent);
}
</style>
