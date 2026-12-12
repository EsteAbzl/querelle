<script setup lang="ts">
import type { Member } from '../mocks/data'

defineProps<{ members: Member[] }>()
</script>

<template>
  <section class="member-list">
    <h2 class="title">Membres</h2>
    <ul>
      <li v-for="member in members" :key="member.user_id" class="member">
        {{ member.username }}
      </li>
    </ul>
  </section>
</template>

<style scoped>
.title {
  display: flex;
  align-items: center;
  height: var(--header-h);
  padding: 0 var(--gap);
  border-bottom: var(--border);
  font-size: 1.1rem;
  font-weight: 600;
}

.member {
  padding: 6px var(--gap);
}
</style>
