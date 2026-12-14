// Chat state: servers, channels, members and messages.
//
// Components read the state and getters, and call the actions. Actions reject
// with ApiError; the caller decides how to show it (toast, inline error).
//
// Data arrives from two sources that must agree: REST responses (actions) and
// realtime events (applyEvent). Every insertion therefore deduplicates by id,
// since the author of a change gets both the response and the event.

import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { httpChatApi, MESSAGE_PAGE_SIZE, type ChatApi } from '../api/chat'
import { mockChatApi } from '../mocks/chatApi'
import type { Channel, ChatEvent, Invite, Member, Message, Role, Server } from '../types'

const isMockMode = import.meta.env.DEV && import.meta.env.VITE_USE_MOCKS === 'true'
const api: ChatApi = isMockMode ? mockChatApi : httpChatApi

export interface ChannelHistory {
  /** Oldest first (see byId). */
  messages: Message[]
  /** False once the oldest message has been loaded. */
  hasOlder: boolean
  loading: boolean
}

/**
 * Arrival order is not guaranteed (docs/api/realtime.md): sort by id. Message ids
 * are UUIDv7, so they follow the write order, as the chat service pages them
 * (`before` / `after` compare ids). Comparing `created_at` strings would not work:
 * the API omits the fraction of a second when it is zero.
 */
function byId(a: Message, b: Message): number {
  return a.id < b.id ? -1 : a.id > b.id ? 1 : 0
}

export const useChatStore = defineStore('chat', () => {
  // ---- State ---------------------------------------------------------------

  const servers = ref<Server[]>([])
  const channelsByServer = ref<Record<string, Channel[]>>({})
  const membersByServer = ref<Record<string, Member[]>>({})
  const historyByChannel = ref<Record<string, ChannelHistory>>({})
  const activeServerId = ref<string | null>(null)
  const activeChannelId = ref<string | null>(null)
  const serversLoaded = ref(false)
  /** Servers being left on purpose: their `unsubscribed` is not a kick. */
  const leaving = new Set<string>()

  // ---- Getters -------------------------------------------------------------

  const activeServer = computed(
    () => servers.value.find((s) => s.id === activeServerId.value) ?? null,
  )
  const activeServerLoaded = computed(
    () =>
      activeServerId.value !== null &&
      channelsByServer.value[activeServerId.value] !== undefined &&
      membersByServer.value[activeServerId.value] !== undefined,
  )
  const activeRole = computed<Role | null>(() => activeServer.value?.role ?? null)
  const activeChannels = computed(() =>
    activeServerId.value ? (channelsByServer.value[activeServerId.value] ?? []) : [],
  )
  const activeChannel = computed(
    () => activeChannels.value.find((c) => c.id === activeChannelId.value) ?? null,
  )
  const activeMembers = computed(() =>
    activeServerId.value ? (membersByServer.value[activeServerId.value] ?? []) : [],
  )
  const activeHistory = computed<ChannelHistory | null>(() =>
    activeChannelId.value ? (historyByChannel.value[activeChannelId.value] ?? null) : null,
  )

  /** Role of a user on a server, null if not a member (or members not loaded). */
  function roleOf(serverId: string, userId: string): Role | null {
    return membersByServer.value[serverId]?.find((m) => m.user_id === userId)?.role ?? null
  }

  // ---- Local mutations (shared by actions and events) ----------------------

  function upsertChannel(channel: Channel): void {
    const list = (channelsByServer.value[channel.server_id] ??= [])
    const index = list.findIndex((c) => c.id === channel.id)
    if (index === -1) list.push(channel)
    else list[index] = channel
  }

  function upsertMember(serverId: string, member: Member): void {
    const list = membersByServer.value[serverId]
    if (!list) return // not loaded yet: the next load will include it
    const index = list.findIndex((m) => m.user_id === member.user_id)
    if (index === -1) list.push(member)
    else list[index] = { ...member, joined_at: list[index]!.joined_at }
  }

  function removeMember(serverId: string, userId: string): void {
    const list = membersByServer.value[serverId]
    if (list) membersByServer.value[serverId] = list.filter((m) => m.user_id !== userId)
  }

  function insertMessages(channelId: string, incoming: Message[]): void {
    const history = historyByChannel.value[channelId]
    if (!history) return // channel never opened: its history is loaded on open
    const known = new Set(history.messages.map((m) => m.id))
    const fresh = incoming.filter((m) => !known.has(m.id))
    if (fresh.length) history.messages = [...history.messages, ...fresh].sort(byId)
  }

  function removeMessage(channelId: string, messageId: string): void {
    const history = historyByChannel.value[channelId]
    if (history) history.messages = history.messages.filter((m) => m.id !== messageId)
  }

  /**
   * Forgets a server: left, kicked or deleted. Called by leaveServer and by
   * the realtime layer on `unsubscribed` with reason `removed`.
   */
  function forgetServer(serverId: string): void {
    servers.value = servers.value.filter((s) => s.id !== serverId)
    for (const channel of channelsByServer.value[serverId] ?? []) {
      delete historyByChannel.value[channel.id]
    }
    delete channelsByServer.value[serverId]
    delete membersByServer.value[serverId]
    if (activeServerId.value === serverId) {
      activeServerId.value = null
      activeChannelId.value = null
    }
  }

  // ---- Navigation ----------------------------------------------------------

  async function loadServers(): Promise<void> {
    servers.value = await api.listServers()
    serversLoaded.value = true
  }

  /** Loads channels and members, then opens the requested channel (or the first one). */
  async function openServer(serverId: string, channelId?: string): Promise<void> {
    activeServerId.value = serverId
    const [channels, members] = await Promise.all([
      api.listChannels(serverId),
      api.listMembers(serverId),
    ])
    channelsByServer.value[serverId] = channels
    membersByServer.value[serverId] = members
    if (activeServerId.value !== serverId) return // the user switched meanwhile
    const target = channels.find((c) => c.id === channelId) ?? channels[0]
    if (target) await openChannel(target.id)
    else activeChannelId.value = null
  }

  /** Makes the channel active and loads its latest messages the first time. */
  async function openChannel(channelId: string): Promise<void> {
    activeChannelId.value = channelId
    if (historyByChannel.value[channelId]) return
    const channel = activeChannels.value.find((c) => c.id === channelId)
    if (!channel) return
    historyByChannel.value[channelId] = { messages: [], hasOlder: true, loading: true }
    // Read back the reactive proxy: mutating the plain object would not update the UI.
    const history = historyByChannel.value[channelId]
    try {
      const page = await api.listMessages(channel.server_id, channelId)
      insertMessages(channelId, page)
      history.hasOlder = page.length === MESSAGE_PAGE_SIZE
    } catch (error) {
      delete historyByChannel.value[channelId] // retried on next open
      throw error
    } finally {
      history.loading = false
    }
  }

  /** Scrolling up. No-op while loading or once the start is reached. */
  async function loadOlderMessages(channelId: string): Promise<void> {
    const history = historyByChannel.value[channelId]
    const oldest = history?.messages[0]
    if (!history || !oldest || history.loading || !history.hasOlder) return
    history.loading = true
    try {
      const page = await api.listMessages(oldest.server_id, channelId, { before: oldest.id })
      insertMessages(channelId, page)
      history.hasOlder = page.length === MESSAGE_PAGE_SIZE
    } finally {
      history.loading = false
    }
  }

  /**
   * After a (re)subscription: fetches what was missed while events were not
   * received, for the data already loaded. Channels and members are reloaded,
   * then each opened channel gets the messages after its newest one. A failing
   * channel does not stop the others; the first error is rethrown at the end.
   */
  async function catchUp(serverId: string): Promise<void> {
    if (channelsByServer.value[serverId] === undefined) return // never opened
    const [channels, members] = await Promise.all([
      api.listChannels(serverId),
      api.listMembers(serverId),
    ])
    if (!servers.value.some((s) => s.id === serverId)) return // forgotten meanwhile
    channelsByServer.value[serverId] = channels
    membersByServer.value[serverId] = members

    let failure: unknown = null
    for (const channel of channels) {
      const history = historyByChannel.value[channel.id]
      // First load in flight: it will return the latest messages anyway.
      if (!history || (history.loading && history.messages.length === 0)) continue
      try {
        await catchUpChannel(serverId, channel.id, history)
      } catch (error) {
        failure ??= error
      }
    }
    if (failure) throw failure
  }

  async function catchUpChannel(
    serverId: string,
    channelId: string,
    history: ChannelHistory,
  ): Promise<void> {
    const newest = history.messages.at(-1)
    if (!newest) {
      // Empty when loaded: no id to start after, take the latest page.
      const page = await api.listMessages(serverId, channelId)
      insertMessages(channelId, page)
      history.hasOlder = page.length === MESSAGE_PAGE_SIZE
      return
    }
    let page: Message[]
    let after = newest.id
    do {
      page = await api.listMessages(serverId, channelId, { after })
      insertMessages(channelId, page)
      after = page.at(-1)?.id ?? after
    } while (page.length === MESSAGE_PAGE_SIZE)
  }

  // ---- Servers and members -------------------------------------------------

  async function createServer(name: string): Promise<Server> {
    const server = await api.createServer(name)
    servers.value.push(server)
    return server
  }

  async function joinServer(code: string): Promise<Server> {
    const server = await api.joinServer(code)
    if (!servers.value.some((s) => s.id === server.id)) servers.value.push(server)
    return server
  }

  function createInvite(serverId: string): Promise<Invite> {
    return api.createInvite(serverId)
  }

  async function leaveServer(serverId: string): Promise<void> {
    // The realtime `unsubscribed` may arrive before the response.
    leaving.add(serverId)
    try {
      await api.leaveServer(serverId)
      forgetServer(serverId)
    } finally {
      leaving.delete(serverId)
    }
  }

  function isLeaving(serverId: string): boolean {
    return leaving.has(serverId)
  }

  async function kickMember(serverId: string, userId: string): Promise<void> {
    await api.kickMember(serverId, userId)
    removeMember(serverId, userId)
  }

  // ---- Channels ------------------------------------------------------------

  async function createChannel(serverId: string, name: string): Promise<Channel> {
    const channel = await api.createChannel(serverId, name)
    upsertChannel(channel)
    return channel
  }

  async function renameChannel(channelId: string, name: string): Promise<Channel> {
    const channel = await api.renameChannel(channelId, name)
    upsertChannel(channel)
    return channel
  }

  // ---- Messages ------------------------------------------------------------

  async function sendMessage(
    serverId: string,
    channelId: string,
    content: string,
  ): Promise<Message> {
    const message = await api.sendMessage(serverId, channelId, content)
    insertMessages(channelId, [message])
    return message
  }

  async function deleteMessage(message: Message): Promise<void> {
    await api.deleteMessage(message.id)
    removeMessage(message.channel_id, message.id)
  }

  // ---- Realtime ------------------------------------------------------------

  /** Applies an event relayed by realtime (`{ op: "event", type, data }`). */
  function applyEvent(event: ChatEvent): void {
    switch (event.type) {
      case 'message.created':
        insertMessages(event.data.channel_id, [event.data])
        break
      case 'message.deleted':
        removeMessage(event.data.channel_id, event.data.id)
        break
      case 'member.added': {
        const { server_id, ...member } = event.data
        upsertMember(server_id, { ...member, joined_at: new Date().toISOString() })
        break
      }
      case 'member.removed':
        removeMember(event.data.server_id, event.data.user_id)
        break
      case 'channel.created':
      case 'channel.renamed': {
        const { server_id, channel_id, name } = event.data
        const existing = channelsByServer.value[server_id]?.find((c) => c.id === channel_id)
        const created_at =
          'created_at' in event.data ? event.data.created_at : (existing?.created_at ?? '')
        upsertChannel({ id: channel_id, server_id, name, created_at })
        break
      }
      case 'server.deleted':
        forgetServer(event.data.server_id)
        break
    }
  }

  return {
    // state
    servers,
    channelsByServer,
    membersByServer,
    historyByChannel,
    activeServerId,
    activeChannelId,
    serversLoaded,
    // getters
    activeServer,
    activeServerLoaded,
    activeRole,
    isMockMode,
    activeChannels,
    activeChannel,
    activeMembers,
    activeHistory,
    roleOf,
    // navigation
    loadServers,
    openServer,
    openChannel,
    loadOlderMessages,
    catchUp,
    // servers and members
    createServer,
    joinServer,
    createInvite,
    leaveServer,
    isLeaving,
    kickMember,
    // channels
    createChannel,
    renameChannel,
    // messages
    sendMessage,
    deleteMessage,
    // realtime
    applyEvent,
    forgetServer,
  }
})
