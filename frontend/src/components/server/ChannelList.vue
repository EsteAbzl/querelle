<script setup lang="ts">
import type { Channel } from '../../types'

defineProps<{ channels: Channel[]; activeId: string | null }>()
defineEmits<{ select: [id: string] }>()
</script>

<template>
  <ul class="channel-list">
    <li v-for="channel in channels" :key="channel.id">
      <button
        type="button"
        class="channel"
        :class="{ active: channel.id === activeId }"
        :aria-current="channel.id === activeId ? 'page' : undefined"
        @click="$emit('select', channel.id)"
      >
        #{{ channel.name }}
      </button>
    </li>
  </ul>
</template>

<style scoped>
.channel {
  display: block;
  width: 100%;
  padding: 8px var(--gap);
  text-align: left;
  color: var(--fg-muted);
}

.channel:hover {
  background: var(--bg-hover);
}

.channel.active {
  color: var(--fg);
  background: var(--bg-selected);
  font-weight: 600;
}
</style>
