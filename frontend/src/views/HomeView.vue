<script setup lang="ts">
import { computed, ref } from 'vue'
import AppHeader from '../components/AppHeader.vue'
import ChannelPanel from '../components/chat/ChannelPanel.vue'
import MemberList from '../components/server/MemberList.vue'
import ServerSidebar from '../components/server/ServerSidebar.vue'
import AppLayout from '../layouts/AppLayout.vue'
import { channels, currentUser, members, messages, server } from '../mocks/data'

const activeChannelId = ref(channels[0]!.id)
const activeChannel = computed(() => channels.find((c) => c.id === activeChannelId.value)!)
const channelMessages = computed(() =>
  messages.filter((m) => m.channel_id === activeChannelId.value),
)
</script>

<template>
  <AppLayout>
    <template #header>
      <AppHeader :username="currentUser.username" />
    </template>
    <template #sidebar>
      <ServerSidebar
        :server="server"
        :channels="channels"
        :active-channel-id="activeChannelId"
        @select-channel="activeChannelId = $event"
      />
    </template>
    <template #main>
      <ChannelPanel
        :channel="activeChannel"
        :messages="channelMessages"
        :current-user-id="currentUser.id"
      />
    </template>
    <template #aside>
      <MemberList :members="members" />
    </template>
  </AppLayout>
</template>
