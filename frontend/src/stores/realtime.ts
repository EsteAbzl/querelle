// Links the WebSocket (api/realtime.ts) to the stores.
//
// - Connected while a session with a username exists, closed on logout.
// - Follows the active server only: subscribe on selection, unsubscribe on change.
// - Events go to chat.applyEvent; a server the user lost access to is forgotten,
//   with a notice.

import { defineStore } from 'pinia'
import { computed, ref, watch } from 'vue'
import { RealtimeConnection, type ConnectionStatus } from '../api/realtime'
import { useChatStore } from './chat'
import { useSessionStore } from './session'
import { useUiStore } from './ui'

export const useRealtimeStore = defineStore('realtime', () => {
  const chat = useChatStore()
  const session = useSessionStore()
  const ui = useUiStore()

  const status = ref<ConnectionStatus>('idle')

  const connection = new RealtimeConnection({
    onStatus: (value) => (status.value = value),
    onEvent(event) {
      chat.applyEvent(event)
      // The gateway sends `unsubscribed` to the removed member and does not relay
      // the event to them: this only guards against a gateway that would.
      if (event.type === 'member.removed' && event.data.user_id === session.me?.id) {
        lostAccess(event.data.server_id)
      }
    },
    onSubscribed() {},
    onRemoved: lostAccess,
    onForbidden: lostAccess,
  })

  /** Kicked, server deleted, or no longer a member: forget the server. */
  function lostAccess(serverId: string): void {
    const server = chat.servers.find((s) => s.id === serverId)
    // Leaving on purpose also ends in `unsubscribed` (removed): no notice then.
    const notify = server !== undefined && !chat.isLeaving(serverId)
    chat.forgetServer(serverId)
    if (notify) ui.notify({ text: `Vous n'avez plus accès au serveur « ${server.name} ».` })
  }

  const enabled = computed(
    () => session.status === 'authenticated' && !!session.me?.username && !chat.isMockMode,
  )

  watch(
    enabled,
    (on) => {
      if (!on) {
        connection.disconnect()
        return
      }
      connection.connect()
      if (chat.activeServerId) connection.subscribe(chat.activeServerId)
    },
    { immediate: true },
  )

  // Synchronous: the subscription must be requested before the caller waits for it.
  watch(
    () => chat.activeServerId,
    (serverId, previous) => {
      if (previous && previous !== serverId) connection.unsubscribe(previous)
      if (serverId && enabled.value) connection.subscribe(serverId)
    },
    { flush: 'sync' },
  )

  return { status }
})
