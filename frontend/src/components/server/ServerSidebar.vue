<script setup lang="ts">
import type { Channel, Server } from '../../types'
import BaseState from '../base/BaseState.vue'
import ChannelList from './ChannelList.vue'
import ServerSelector from './ServerSelector.vue'

defineProps<{
  server: Server | null
  channels: Channel[]
  activeChannelId: string | null
  loading: boolean
  error: string | null
}>()
defineEmits<{ selectChannel: [id: string]; retry: [] }>()
</script>

<template>
  <div class="server-sidebar">
    <ServerSelector :name="server?.name ?? 'Aucun serveur'" />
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
        @select="$emit('selectChannel', $event)"
      />
    </BaseState>
  </div>
</template>
