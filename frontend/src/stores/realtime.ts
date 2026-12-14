// Links the WebSocket (api/realtime.ts) to the stores.
//
// - Connected while a session with a username exists, closed on logout.
// - Follows one server, the active one: subscribe on selection, unsubscribe on
//   change. follow() lets the caller wait for `subscribed` before loading the
//   history (arc42 §6.2).
// - Each `subscribed` catches up what was missed (reconnection, or coming back
//   to a server whose data is cached).
// - Events go to chat.applyEvent; a server the user lost access to is forgotten,
//   with a notice.

import { defineStore } from 'pinia'
import { computed, ref, watch } from 'vue'
import { errorMessage } from '../api/errors'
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
    onSubscribed(serverId) {
      // No-op the first time (nothing loaded yet): the caller loads after this.
      chat.catchUp(serverId).catch((error) => {
        ui.notify({
          kind: 'error',
          text: `Messages manqués non récupérés : ${errorMessage(error)}`,
        })
      })
    },
    onRemoved: lostAccess,
    onForbidden: lostAccess,
  })

  /** Kicked, server deleted, or no longer a member: forget the server. */
  function lostAccess(serverId: string): void {
    const server = chat.servers.find((s) => s.id === serverId)
    // Leaving on purpose also ends in `unsubscribed` (removed): no notice then.
    const notify = server !== undefined && !chat.isLeaving(serverId)
    chat.forgetServer(serverId)
    // Refused while being opened: follow the active server again.
    if (followed === serverId) setFollowed(chat.activeServerId)
    if (notify) ui.notify({ text: `Vous n'avez plus accès au serveur « ${server.name} ».` })
  }

  const enabled = computed(
    () => session.status === 'authenticated' && !!session.me?.username && !chat.isMockMode,
  )

  /** The server whose events we want: the one being opened, else the active one. */
  let followed: string | null = null

  function setFollowed(serverId: string | null): void {
    if (serverId === followed) return
    if (followed) connection.unsubscribe(followed)
    followed = serverId
    if (serverId && enabled.value) connection.subscribe(serverId)
  }

  watch(
    enabled,
    (on) => {
      if (!on) {
        connection.disconnect()
        return
      }
      connection.connect()
      if (followed) connection.subscribe(followed)
    },
    { immediate: true },
  )

  // Server changed elsewhere (forgotten, opened from an invite).
  watch(() => chat.activeServerId, setFollowed, { flush: 'sync' })

  /**
   * Subscribes to a server about to be opened. Resolves once it is subscribed
   * (true), or false on refusal, on another follow(), or after timeoutMs: the
   * history is then loaded anyway and the next `subscribed` catches up.
   */
  function follow(serverId: string, timeoutMs = 3_000): Promise<boolean> {
    setFollowed(serverId)
    return enabled.value ? connection.waitSubscribed(serverId, timeoutMs) : Promise.resolve(false)
  }

  return { status, follow }
})
