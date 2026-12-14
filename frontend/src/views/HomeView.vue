<script setup lang="ts">
import { computed, onMounted, ref, useTemplateRef, watch } from 'vue'
import { errorMessage } from '../api/errors'
import AppHeader from '../components/AppHeader.vue'
import BaseState from '../components/base/BaseState.vue'
import ChannelPanel from '../components/chat/ChannelPanel.vue'
import MemberList from '../components/server/MemberList.vue'
import ServerSidebar from '../components/server/ServerSidebar.vue'
import AppLayout from '../layouts/AppLayout.vue'
import { currentUser as mockCurrentUser } from '../mocks/data'
import { useChatStore } from '../stores/chat'
import { useRealtimeStore } from '../stores/realtime'
import { useSessionStore } from '../stores/session'

const chat = useChatStore()
const layout = useTemplateRef<InstanceType<typeof AppLayout>>('layout')
const session = useSessionStore()
const realtime = useRealtimeStore()

const serversError = ref<string | null>(null)
/** Channels and members of the active server (they load together). */
const serverError = ref<string | null>(null)
/** Messages of the active channel. */
const channelError = ref<string | null>(null)

const serversLoading = computed(() => !chat.serversLoaded && !serversError.value)
const serverLoading = computed(
  () => chat.activeServerId !== null && !chat.activeServerLoaded && !serverError.value,
)
const messagesLoading = computed(
  () => chat.activeHistory?.loading ?? (chat.activeChannelId !== null && !channelError.value),
)

async function loadServers(): Promise<void> {
  serversError.value = null
  try {
    await chat.loadServers()
  } catch (error) {
    serversError.value = errorMessage(error)
    return
  }
  const active = chat.servers.find((server) => server.id === chat.activeServerId)
  const first = active ?? chat.servers[0]
  if (first) await openServer(first.id)
}

/** Server waiting for its subscription: a request for another one replaces it. */
let pendingServerId: string | null = null

async function openServer(serverId: string): Promise<void> {
  if (pendingServerId === serverId) return // already on its way
  pendingServerId = serverId
  serverError.value = null
  channelError.value = null
  // Subscribe first, then load: nothing published in between is lost (arc42 §6.2).
  await realtime.follow(serverId)
  if (pendingServerId !== serverId) return // the user picked another server meanwhile
  pendingServerId = null
  if (!chat.servers.some((server) => server.id === serverId)) return // refused
  try {
    await chat.openServer(serverId)
  } catch (error) {
    // openServer also opens a channel: tell which of the two failed.
    if (chat.activeServerLoaded) channelError.value = errorMessage(error)
    else serverError.value = errorMessage(error)
  }
}

async function openChannel(channelId: string): Promise<void> {
  // On small screens the channel list is a drawer: show the messages.
  void layout.value?.closeDrawers()
  channelError.value = null
  try {
    await chat.openChannel(channelId)
  } catch (error) {
    if (chat.activeChannelId === channelId) channelError.value = errorMessage(error)
  }
}

function retryServer(): void {
  if (chat.activeServerId) void openServer(chat.activeServerId)
}

function retryChannel(): void {
  if (chat.activeChannelId) void openChannel(chat.activeChannelId)
}

async function openFirstRemainingServer(): Promise<void> {
  const first = chat.servers[0]
  if (first) await openServer(first.id)
}

onMounted(loadServers)

// Kicked or server deleted (realtime): show another server.
watch(
  () => chat.activeServerId,
  (serverId) => {
    // Unless another server is already being opened.
    if (serverId === null && chat.serversLoaded && pendingServerId === null) {
      void openFirstRemainingServer()
    }
  },
)
</script>

<template>
  <AppLayout ref="layout">
    <template #header>
      <AppHeader :username="session.me?.username ?? ''" :mock-data="chat.isMockMode" />
    </template>
    <template #sidebar>
      <ServerSidebar
        :servers="chat.servers"
        :server="chat.activeServer"
        :channels="chat.activeChannels"
        :active-channel-id="chat.activeChannelId"
        :loading="serversLoading || serverLoading"
        :error="serverError"
        @select-server="openServer"
        @server-left="openFirstRemainingServer"
        @select-channel="openChannel"
        @retry="retryServer"
      />
    </template>
    <template #main>
      <ChannelPanel
        v-if="chat.activeChannel"
        :channel="chat.activeChannel"
        :history="chat.activeHistory"
        :loading="messagesLoading"
        :error="channelError"
        :current-user-id="chat.isMockMode ? mockCurrentUser.id : (session.me?.id ?? null)"
        :can-moderate="chat.activeRole === 'admin'"
        @retry="retryChannel"
      />
      <div v-else class="main-state">
        <BaseState
          :loading="serversLoading || serverLoading"
          :error="serversError ?? serverError"
          :empty="true"
          :empty-text="
            chat.servers.length === 0
              ? 'Vous n\'avez encore aucun serveur : créez-en un ou rejoignez-en un avec un code.'
              : 'Ce serveur n\'a aucun channel.'
          "
          :lines="6"
          label="Chargement"
          @retry="serversError ? loadServers() : retryServer()"
        />
      </div>
    </template>
    <template #aside>
      <MemberList
        v-if="chat.activeServerId"
        :server-id="chat.activeServerId"
        :members="chat.activeMembers"
        :loading="serverLoading"
        :error="serverError"
        :is-admin="chat.activeRole === 'admin'"
        :current-user-id="session.me?.id ?? null"
        @retry="retryServer"
      />
    </template>
  </AppLayout>
</template>

<style scoped>
.main-state {
  display: flex;
  flex-direction: column;
  height: 100%;
}
</style>
