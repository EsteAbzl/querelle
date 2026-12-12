<script setup lang="ts">
import UserMenu from './UserMenu.vue'

defineProps<{ username: string }>()
</script>

<template>
  <div class="app-header">
    <h1 class="logo">Querelle</h1>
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

.logo {
  font-family: Georgia, 'Times New Roman', serif;
  font-size: 1.75rem;
  font-weight: normal;
}
</style>
