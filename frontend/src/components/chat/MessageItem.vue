<script setup lang="ts">
import { computed } from 'vue'
import type { Message } from '../../types'

const props = defineProps<{ message: Message; currentUserId: string | null }>()

const dateFormat = new Intl.DateTimeFormat('fr-FR', { dateStyle: 'medium', timeStyle: 'short' })

const isMine = computed(() => props.message.author_id === props.currentUserId)
const date = computed(() => dateFormat.format(new Date(props.message.created_at)))
</script>

<template>
  <article class="message">
    <header class="meta">
      <span class="author" :class="{ mine: isMine }">
        {{ isMine ? 'Vous' : message.author_username }}
      </span>
      <time class="date" :datetime="message.created_at">{{ date }}</time>
    </header>
    <p class="content">{{ message.content }}</p>
  </article>
</template>

<style scoped>
.meta {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  margin-bottom: 4px;
}

.author {
  font-weight: 600;
}

.author.mine {
  color: var(--accent);
}

.date {
  font-size: 0.75rem;
  color: var(--fg-muted);
}

.content {
  padding: 10px var(--gap);
  border: var(--border);
  border-radius: 6px;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
</style>
