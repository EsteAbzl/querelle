<script setup lang="ts">
import type { Channel, Server } from '../mocks/data'
import ChannelList from './ChannelList.vue'
import ServerSelector from './ServerSelector.vue'

defineProps<{ server: Server; channels: Channel[]; activeChannelId: string }>()
defineEmits<{ selectChannel: [id: string] }>()
</script>

<template>
  <div class="server-sidebar">
    <ServerSelector :name="server.name" />
    <ChannelList
      :channels="channels"
      :active-id="activeChannelId"
      @select="$emit('selectChannel', $event)"
    />
  </div>
</template>
