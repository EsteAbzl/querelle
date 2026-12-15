<script setup lang="ts">
import { computed, reactive, useId, useTemplateRef } from 'vue'
import { errorMessage } from '../../api/errors'
import { useChatStore } from '../../stores/chat'
import type { Channel } from '../../types'
import BaseButton from '../base/BaseButton.vue'

/** Limit of the chat service (docs/api/chat.md). */
const MAX_LENGTH = 2000
const COUNTER_FROM = MAX_LENGTH - 200

const props = defineProps<{ channel: Channel }>()

const chat = useChatStore()
const field = useTemplateRef<HTMLTextAreaElement>('field')
const errorId = useId()
const counterId = useId()

const drafts = reactive<Record<string, string>>({})
const sending = reactive(new Set<string>())
const errors = reactive<Record<string, string>>({})

const draft = computed({
  get: () => drafts[props.channel.id] ?? '',
  set: (value: string) => {
    drafts[props.channel.id] = value
  },
})
const isSending = computed(() => sending.has(props.channel.id))
const error = computed(() => errors[props.channel.id] ?? null)
const canSend = computed(() => draft.value.trim().length > 0 && !isSending.value)
const describedBy = computed(
  () =>
    [error.value && errorId, draft.value.length >= COUNTER_FROM && counterId]
      .filter(Boolean)
      .join(' ') || undefined,
)

async function send(): Promise<void> {
  if (!canSend.value) return
  // The user may switch channels while the request runs: keep the target.
  const { id: channelId, server_id: serverId } = props.channel
  const content = draft.value.trim()
  sending.add(channelId)
  delete errors[channelId]
  try {
    await chat.sendMessage(serverId, channelId, content)
    delete drafts[channelId]
  } catch (err) {
    errors[channelId] = errorMessage(err)
  } finally {
    sending.delete(channelId)
  }
}

function onKeydown(event: KeyboardEvent): void {
  // isComposing: Enter validates an IME composition, it must not send.
  if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
    event.preventDefault()
    void send()
  }
}

defineExpose({ focus: () => field.value?.focus() })
</script>

<template>
  <form class="message-input" :aria-busy="isSending || undefined" @submit.prevent="send">
    <div class="row">
      <textarea
        ref="field"
        v-model="draft"
        class="field"
        rows="1"
        :maxlength="MAX_LENGTH"
        :readonly="isSending"
        :placeholder="`Message #${channel.name}`"
        :aria-label="`Message #${channel.name}`"
        :aria-invalid="error ? true : undefined"
        :aria-describedby="describedBy"
        @keydown="onKeydown"
      />
      <BaseButton
        class="send"
        type="submit"
        variant="ghost"
        icon
        aria-label="Envoyer"
        :loading="isSending"
        :disabled="!draft.trim()"
      >
        <svg viewBox="0 0 24 24" width="24" height="24" aria-hidden="true">
          <path
            d="M3 11 21 3l-8 18-2-8-8-2Z"
            fill="none"
            stroke="currentColor"
            stroke-width="2"
            stroke-linejoin="round"
          />
        </svg>
      </BaseButton>
    </div>
    <p v-if="error" :id="errorId" class="error" role="alert">Message non envoyé : {{ error }}</p>
    <p v-if="draft.length >= COUNTER_FROM" :id="counterId" class="counter">
      {{ draft.length }} / {{ MAX_LENGTH }} caractères
    </p>
  </form>
</template>

<style scoped>
.message-input {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: var(--gap);
  border-top: var(--border);
}

.row {
  display: flex;
  align-items: flex-end;
  gap: var(--gap);
}

.field {
  flex: 1;
  min-width: 0;
  overflow-wrap: anywhere;
  resize: none;
  font: inherit;
  color: inherit;
  background: var(--bg);
  padding: 8px var(--gap);
  border: var(--border);
  border-radius: var(--radius);
  field-sizing: content;
  max-height: 30vh;
}

.field[aria-invalid='true'] {
  border-color: var(--danger);
}

.field[readonly] {
  color: var(--fg-muted);
}

.send {
  color: var(--accent);
}

.error {
  color: var(--danger);
  font-size: 0.875rem;
}

.counter {
  align-self: flex-end;
  color: var(--fg-muted);
  font-size: 0.75rem;
}
</style>
