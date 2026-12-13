<script setup lang="ts">
import { nextTick, onMounted, useTemplateRef, watch } from 'vue'
import type { Message } from '../../types'
import BaseState from '../base/BaseState.vue'
import MessageItem from './MessageItem.vue'

const props = defineProps<{
  messages: Message[]
  loading: boolean
  error: string | null
  currentUserId: string | null
}>()
defineEmits<{ retry: [] }>()

const list = useTemplateRef<HTMLElement>('list')

async function scrollToBottom() {
  await nextTick()
  if (list.value) list.value.scrollTop = list.value.scrollHeight
}

onMounted(scrollToBottom)
watch(() => props.messages, scrollToBottom)
</script>

<template>
  <div ref="list" class="message-list" :aria-busy="loading || undefined">
    <BaseState
      :loading="loading && messages.length === 0"
      :error
      :empty="messages.length === 0"
      empty-text="Aucun message pour l'instant."
      :lines="6"
      label="Chargement des messages"
      @retry="$emit('retry')"
    >
      <MessageItem
        v-for="message in messages"
        :key="message.id"
        :message="message"
        :current-user-id="currentUserId"
      />
    </BaseState>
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
</style>
