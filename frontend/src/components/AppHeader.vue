<script setup lang="ts">
import UserMenu from './UserMenu.vue'

withDefaults(defineProps<{ username: string; mockData?: boolean }>(), { mockData: false })
</script>

<template>
  <div class="app-header">
    <h1 class="logo">Querelle</h1>
    <span v-if="mockData" class="mock-indicator">Données de démonstration</span>
    <UserMenu :username="username" />
  </div>
</template>

<style scoped>
.app-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  height: 100%;
  padding: 0 calc(var(--gap) * 2);
}

.mock-indicator {
  padding: 4px 8px;
  border-radius: 999px;
  background: var(--bg-muted);
  color: var(--fg-muted);
  font-size: 0.8rem;
}

.logo {
  font-family: Georgia, 'Times New Roman', serif;
  font-size: 1.75rem;
  font-weight: normal;
}
</style>
