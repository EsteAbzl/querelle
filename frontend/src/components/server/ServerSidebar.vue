<script setup lang="ts">
import type { Channel, Server } from '../../types'
import BaseState from '../base/BaseState.vue'
import ChannelList from './ChannelList.vue'
import ServerSelector from './ServerSelector.vue'

defineProps<{
  servers: Server[]
  server: Server | null
  channels: Channel[]
  activeChannelId: string | null
  loading: boolean
  error: string | null
}>()
defineEmits<{
  selectChannel: [id: string]
  selectServer: [id: string]
  serverLeft: []
  retry: []
}>()
</script>

<template>
  <div class="server-sidebar">
    <ServerSelector
      :servers
      :server
      @select-server="$emit('selectServer', $event)"
      @server-left="$emit('serverLeft')"
    />
    <BaseState
      v-if="server || loading"
      :loading
      :error
      label="Chargement des channels"
      @retry="$emit('retry')"
    >
      <ChannelList
        :channels="channels"
        :active-id="activeChannelId"
        :server-id="server?.id ?? null"
        :role="server?.role ?? null"
        @select="$emit('selectChannel', $event)"
      />
    </BaseState>
  </div>
</template>
