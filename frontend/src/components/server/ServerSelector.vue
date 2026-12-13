<script setup lang="ts">
defineProps<{ name: string }>()
</script>

<template>
  <button class="server-selector" type="button" aria-haspopup="menu">
    <span class="name">{{ name }}</span>
    <span class="chevron" aria-hidden="true">⌄</span>
  </button>
</template>

<style scoped>
.server-selector {
  display: flex;
  align-items: center;
  justify-content: space-between;
  width: 100%;
  height: var(--header-h);
  padding: 0 var(--gap);
  border-bottom: var(--border);
  font-size: 1.1rem;
  font-weight: 600;
}

.name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.chevron {
  line-height: 0.5;
  font-size: 1.4rem;
}
</style>
