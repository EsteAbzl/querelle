<script setup lang="ts">
import { computed } from 'vue'
import type { Message } from '../../types'

const props = defineProps<{
  message: Message
  currentUserId: string | null
  canDelete: boolean
}>()
defineEmits<{ delete: [message: Message] }>()

const dateFormat = new Intl.DateTimeFormat('fr-FR', { dateStyle: 'medium', timeStyle: 'short' })

const isMine = computed(() => props.message.author_id === props.currentUserId)
const date = computed(() => dateFormat.format(new Date(props.message.created_at)))
</script>

<template>
  <article class="message" :data-message-id="message.id">
    <header class="meta">
      <span class="author" :class="{ mine: isMine }">
        {{ isMine ? 'Vous' : message.author_username }}
      </span>
      <span class="end">
        <time class="date" :datetime="message.created_at">{{ date }}</time>
        <button
          v-if="canDelete"
          type="button"
          class="delete"
          :aria-label="`Supprimer le message de ${isMine ? 'vous' : message.author_username}, ${date}`"
          title="Supprimer"
          @click="$emit('delete', message)"
        >
          <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">
            <path
              d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"
              fill="none"
              stroke="currentColor"
              stroke-width="2"
              stroke-linejoin="round"
            />
          </svg>
        </button>
      </span>
    </header>
    <p class="content">{{ message.content }}</p>
  </article>
</template>

<style scoped>
.meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--gap);
  margin-bottom: 4px;
}

.author {
  font-weight: 600;
}

.author.mine {
  color: var(--accent);
}

.end {
  display: flex;
  align-items: center;
  gap: 6px;
}

.date {
  font-size: 0.75rem;
  color: var(--fg-muted);
}

.delete {
  display: flex;
  padding: 2px;
  border-radius: var(--radius);
  color: var(--fg-muted);
}

.delete:hover {
  color: var(--danger);
  background: var(--bg-muted);
}

@media (hover: hover) {
  .delete {
    opacity: 0;
  }

  .message:hover .delete,
  .delete:focus-visible {
    opacity: 1;
  }
}

.content {
  padding: 10px var(--gap);
  border: var(--border);
  border-radius: 6px;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
</style>
