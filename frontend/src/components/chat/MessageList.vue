<script setup lang="ts">
// Mount with :key="channel.id". overflow-anchor is off: the browser's
// scroll anchoring would add up with ours.

import { computed, nextTick, onMounted, ref, useTemplateRef, watch } from 'vue'
import type { Message } from '../../types'
import BaseButton from '../base/BaseButton.vue'
import BaseState from '../base/BaseState.vue'
import MessageItem from './MessageItem.vue'

const props = defineProps<{
  channelName: string
  messages: Message[]
  loading: boolean
  loadingOlder: boolean
  hasOlder: boolean
  error: string | null
  olderError: string | null
  currentUserId: string | null
  canModerate: boolean
}>()
const emit = defineEmits<{
  retry: []
  loadOlder: []
  delete: [message: Message]
}>()

const EDGE = 48
const LOAD_OLDER_AT = 300

const scroller = useTemplateRef<HTMLElement>('scroller')
const atBottom = ref(true)
const unread = ref(0)

const showTopRow = computed(() => props.messages.length > 0)

function isNearBottom(el: HTMLElement): boolean {
  return el.scrollHeight - el.scrollTop - el.clientHeight < EDGE
}

function scrollToBottom(smooth = false): void {
  const el = scroller.value
  if (!el) return
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  el.scrollTo({
    top: el.scrollHeight,
    behavior: smooth && !reduced ? 'smooth' : 'auto',
  })
}

function maybeLoadOlder(el: HTMLElement): void {
  if (el.scrollTop < LOAD_OLDER_AT && props.hasOlder && !props.loadingOlder && !props.olderError) {
    emit('loadOlder')
  }
}

function onScroll(): void {
  const el = scroller.value
  if (!el) return
  atBottom.value = isNearBottom(el)
  if (atBottom.value) unread.value = 0
  maybeLoadOlder(el)
}

function canDelete(message: Message): boolean {
  return props.canModerate || message.author_id === props.currentUserId
}

function captureAnchor(el: HTMLElement): { id: string; offset: number } | null {
  for (const item of el.querySelectorAll<HTMLElement>('[data-message-id]')) {
    if (item.offsetTop + item.offsetHeight > el.scrollTop) {
      return {
        id: item.dataset.messageId!,
        offset: item.offsetTop - el.scrollTop,
      }
    }
  }
  return null
}

function restoreAnchor(el: HTMLElement, anchor: { id: string; offset: number }): void {
  for (const item of el.querySelectorAll<HTMLElement>('[data-message-id]')) {
    if (item.dataset.messageId === anchor.id) {
      el.scrollTop = item.offsetTop - anchor.offset
      return
    }
  }
}

// 'pre': runs before the DOM is patched, so the old positions can be measured.
watch(
  () => props.messages,
  async (messages, previous) => {
    const el = scroller.value
    if (!el) return
    const wasAtBottom = isNearBottom(el)
    const anchor = wasAtBottom ? null : captureAnchor(el)
    const lastId = previous.at(-1)?.id
    // Ids are UUIDv7, sorted: anything after the previous last one is new.
    const appended = lastId ? messages.filter((m) => m.id > lastId) : []
    const sentByMe = appended.some((m) => m.author_id === props.currentUserId)

    await nextTick()
    if (wasAtBottom || sentByMe) {
      scrollToBottom()
      unread.value = 0
    } else {
      if (anchor) restoreAnchor(el, anchor)
      unread.value += appended.length
    }
    atBottom.value = isNearBottom(el)
    // Too few messages to scroll: the scroll event would never fire.
    if (el.scrollHeight <= el.clientHeight) maybeLoadOlder(el)
  },
  { flush: 'pre' },
)

onMounted(() => scrollToBottom())
</script>

<template>
  <div class="message-list">
    <div
      ref="scroller"
      class="scroller"
      :aria-busy="loading || undefined"
      @scroll.passive="onScroll"
    >
      <!-- Fixed height, whatever its content: the messages below do not move. -->
      <div v-if="showTopRow" class="top-row">
        <p v-if="olderError" class="older-error" role="alert">
          {{ olderError }}
          <BaseButton variant="ghost" @click="emit('loadOlder')">Réessayer</BaseButton>
        </p>
        <p v-else-if="loadingOlder" class="muted" role="status">
          Chargement des messages précédents…
        </p>
        <p v-else-if="!hasOlder" class="muted">Début de #{{ channelName }}</p>
      </div>
      <BaseState
        :loading="loading && messages.length === 0"
        :error
        :empty="messages.length === 0"
        empty-text="Aucun message pour l'instant."
        :lines="6"
        label="Chargement des messages"
        @retry="emit('retry')"
      >
        <div class="messages" role="log" :aria-label="`Messages de #${channelName}`">
          <MessageItem
            v-for="message in messages"
            :key="message.id"
            :message
            :current-user-id="currentUserId"
            :can-delete="canDelete(message)"
            @delete="emit('delete', $event)"
          />
        </div>
      </BaseState>
    </div>
    <BaseButton
      v-if="!atBottom && unread > 0"
      class="new-messages"
      variant="primary"
      @click="scrollToBottom(true)"
    >
      {{ unread === 1 ? '1 nouveau message' : `${unread} nouveaux messages` }} ↓
    </BaseButton>
  </div>
</template>

<style scoped>
.message-list {
  position: relative;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.scroller {
  /* offsetParent of the messages, for captureAnchor. */
  position: relative;
  display: flex;
  flex-direction: column;
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  overflow-anchor: none;
  padding: 0 calc(var(--gap) * 1.5) var(--gap);
}

.top-row {
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  height: 2.75rem;
  font-size: 0.875rem;
}

.muted {
  color: var(--fg-muted);
}

.older-error {
  display: flex;
  align-items: center;
  gap: var(--gap);
  color: var(--danger);
}

.messages {
  display: flex;
  flex-direction: column;
  gap: calc(var(--gap) * 1.5);
}

.new-messages {
  position: absolute;
  bottom: var(--gap);
  left: 50%;
  transform: translateX(-50%);
  box-shadow: 0 2px 8px rgb(0 0 0 / 0.2);
}
</style>
