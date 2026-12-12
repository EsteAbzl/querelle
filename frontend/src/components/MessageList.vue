<script setup lang="ts">
import { nextTick, onMounted, useTemplateRef, watch } from 'vue'
import type { Message } from '../mocks/data'
import MessageItem from './MessageItem.vue'

const props = defineProps<{ messages: Message[]; currentUserId: string }>()

const list = useTemplateRef<HTMLElement>('list')

async function scrollToBottom() {
  await nextTick()
  if (list.value) list.value.scrollTop = list.value.scrollHeight
}

onMounted(scrollToBottom)
watch(() => props.messages, scrollToBottom)
</script>

<template>
  <div ref="list" class="message-list">
    <p v-if="messages.length === 0" class="empty">Aucun message pour l'instant.</p>
    <MessageItem
      v-for="message in messages"
      :key="message.id"
      :message="message"
      :current-user-id="currentUserId"
    />
  </div>
</template>

<style scoped>
.message-list {
  display: flex;
  flex-direction: column;
  gap: calc(var(--gap) * 1.5);
  min-height: 0;
  overflow-y: auto;
  padding: var(--gap) calc(var(--gap) * 1.5);
}

.empty {
  margin: auto;
  color: var(--fg-muted);
}
</style>
