<script setup lang="ts">
import { computed, nextTick, ref, useTemplateRef, watch } from 'vue'
import { errorMessage } from '../../api/errors'
import { useChatStore, type ChannelHistory } from '../../stores/chat'
import type { Channel, Message } from '../../types'
import ConnectionStatus from './ConnectionStatus.vue'
import MessageInput from './MessageInput.vue'
import MessageList from './MessageList.vue'

const props = defineProps<{
  channel: Channel
  history: ChannelHistory | null
  loading: boolean
  error: string | null
  currentUserId: string | null
  canModerate: boolean
}>()
defineEmits<{ retry: [] }>()

const chat = useChatStore()
const input = useTemplateRef<InstanceType<typeof MessageInput>>('input')

const messages = computed(() => props.history?.messages ?? [])
const loadingOlder = computed(() => !!props.history?.loading && messages.value.length > 0)

const olderError = ref<string | null>(null)

async function loadOlder(): Promise<void> {
  const channelId = props.channel.id
  olderError.value = null
  try {
    await chat.loadOlderMessages(channelId)
  } catch (error) {
    if (props.channel.id === channelId) olderError.value = errorMessage(error)
  }
}

const deleting = new Set<string>()
const deleteError = ref<string | null>(null)

async function deleteMessage(message: Message): Promise<void> {
  if (deleting.has(message.id)) return
  deleting.add(message.id)
  deleteError.value = null
  try {
    await chat.deleteMessage(message)
    // The clicked button went away with the message.
    await nextTick()
    input.value?.focus()
  } catch (error) {
    deleteError.value = errorMessage(error)
  } finally {
    deleting.delete(message.id)
  }
}

watch(
  () => props.channel.id,
  () => {
    olderError.value = null
    deleteError.value = null
  },
)
</script>

<template>
  <section class="channel-panel">
    <header class="title-bar">
      <h2 class="title">#{{ channel.name }}</h2>
      <ConnectionStatus />
    </header>
    <MessageList
      :key="channel.id"
      :channel-name="channel.name"
      :messages
      :loading
      :loading-older="loadingOlder"
      :has-older="history?.hasOlder ?? false"
      :error
      :older-error="olderError"
      :current-user-id="currentUserId"
      :can-moderate="canModerate"
      @retry="$emit('retry')"
      @load-older="loadOlder"
      @delete="deleteMessage"
    />
    <p v-if="deleteError" class="error" role="alert">Message non supprimé : {{ deleteError }}</p>
    <MessageInput ref="input" :channel />
  </section>
</template>

<style scoped>
.channel-panel {
  display: grid;
  grid-template-rows: auto 1fr auto auto;
  height: 100%;
  min-height: 0;
}

.title-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--gap);
  height: var(--header-h);
  padding: 0 calc(var(--gap) * 1.5);
  border-bottom: var(--border);
}

.title {
  overflow: hidden;
  font-size: 1.1rem;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.error {
  padding: 4px var(--gap) 0;
  color: var(--danger);
  font-size: 0.875rem;
}
</style>
