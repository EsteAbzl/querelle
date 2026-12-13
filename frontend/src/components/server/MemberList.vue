<script setup lang="ts">
import type { Member } from '../../types'
import BaseState from '../base/BaseState.vue'

defineProps<{ members: Member[]; loading: boolean; error: string | null }>()
defineEmits<{ retry: [] }>()
</script>

<template>
  <section class="member-list" :aria-busy="loading || undefined">
    <h2 class="title">Membres</h2>
    <BaseState :loading :error label="Chargement des membres" @retry="$emit('retry')">
      <ul>
        <li v-for="member in members" :key="member.user_id" class="member">
          {{ member.username }}
        </li>
      </ul>
    </BaseState>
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
