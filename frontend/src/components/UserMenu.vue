<script setup lang="ts">
defineProps<{ username: string }>()
</script>

<template>
  <button class="user-menu" type="button" aria-haspopup="menu">
    <span>{{ username }}</span>
    <span class="chevron" aria-hidden="true">⌄</span>
  </button>
</template>

<style scoped>
.user-menu {
  display: flex;
  align-items: center;
  gap: var(--gap);
  font-size: 1.1rem;
}

.chevron {
  line-height: 0.5;
  font-size: 1.4rem;
}
</style>
