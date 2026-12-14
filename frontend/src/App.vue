<script setup lang="ts">
import ToastHost from './components/base/ToastHost.vue'
import { useRealtimeStore } from './stores/realtime'

// Opens and closes the WebSocket with the session.
useRealtimeStore()
</script>

<template>
  <RouterView />
  <ToastHost />
</template>
