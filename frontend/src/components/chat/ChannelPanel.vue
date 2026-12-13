<script setup lang="ts">
import type { Channel, Message } from '../../types'
import MessageInput from './MessageInput.vue'
import MessageList from './MessageList.vue'

defineProps<{
  channel: Channel
  messages: Message[]
  loading: boolean
  error: string | null
  currentUserId: string | null
}>()
defineEmits<{ retry: [] }>()
</script>

<template>
  <section class="channel-panel">
    <h2 class="title">#{{ channel.name }}</h2>
    <MessageList
      :messages
      :loading
      :error
      :current-user-id="currentUserId"
      @retry="$emit('retry')"
    />
    <MessageInput :channel-name="channel.name" />
  </section>
</template>

<style scoped>
.channel-panel {
  display: grid;
  grid-template-rows: auto 1fr auto;
  height: 100%;
  min-height: 0;
}

.title {
  display: flex;
  align-items: center;
  height: var(--header-h);
  padding: 0 calc(var(--gap) * 1.5);
  border-bottom: var(--border);
  font-size: 1.1rem;
  font-weight: 600;
}
</style>
