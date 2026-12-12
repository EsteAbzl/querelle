// Chat service routes (docs/api/chat.md).
//
// The store depends on the ChatApi interface, not on HTTP: tests can pass
// another implementation.
// Every method rejects with ApiError on failure.

import type { Channel, Invite, Member, Message, Server } from '../types'
import { request } from './client'

/** Page size for the message history. */
export const MESSAGE_PAGE_SIZE = 50

export interface MessagePage {
  /** Older than this message id (scrolling up). */
  before?: string
  /** Newer than this message id (catching up after a reconnection). */
  after?: string
  limit?: number
}

export interface ChatApi {
  listServers(): Promise<Server[]>
  /** The creator becomes the admin; a `general` channel is created. */
  createServer(name: string): Promise<Server>
  joinServer(code: string): Promise<Server>
  /** Leaving as the admin deletes the server. */
  leaveServer(serverId: string): Promise<void>
  createInvite(serverId: string): Promise<Invite>

  listMembers(serverId: string): Promise<Member[]>
  kickMember(serverId: string, userId: string): Promise<void>

  listChannels(serverId: string): Promise<Channel[]>
  createChannel(serverId: string, name: string): Promise<Channel>
  renameChannel(channelId: string, name: string): Promise<Channel>

  listMessages(serverId: string, channelId: string, page?: MessagePage): Promise<Message[]>
  sendMessage(serverId: string, channelId: string, content: string): Promise<Message>
  deleteMessage(messageId: string): Promise<void>
}

const enc = encodeURIComponent

export const httpChatApi: ChatApi = {
  listServers: () => request('GET', '/api/servers'),
  createServer: (name) => request('POST', '/api/servers', { body: { name } }),
  joinServer: (code) => request('POST', `/api/invites/${enc(code)}/join`),
  leaveServer: (serverId) => request('DELETE', `/api/servers/${enc(serverId)}/members/me`),
  createInvite: (serverId) => request('POST', `/api/servers/${enc(serverId)}/invites`),

  listMembers: (serverId) => request('GET', `/api/servers/${enc(serverId)}/members`),
  kickMember: (serverId, userId) =>
    request('DELETE', `/api/servers/${enc(serverId)}/members/${enc(userId)}`),

  listChannels: (serverId) => request('GET', `/api/servers/${enc(serverId)}/channels`),
  createChannel: (serverId, name) =>
    request('POST', `/api/servers/${enc(serverId)}/channels`, { body: { name } }),
  renameChannel: (channelId, name) =>
    request('PATCH', `/api/channels/${enc(channelId)}`, { body: { name } }),

  listMessages(serverId, channelId, { before, after, limit = MESSAGE_PAGE_SIZE } = {}) {
    const query = new URLSearchParams({ limit: String(limit) })
    if (before) query.set('before', before)
    if (after) query.set('after', after)
    return request(
      'GET',
      `/api/servers/${enc(serverId)}/channels/${enc(channelId)}/messages?${query}`,
    )
  },
  sendMessage: (serverId, channelId, content) =>
    request('POST', `/api/servers/${enc(serverId)}/channels/${enc(channelId)}/messages`, {
      body: { content },
    }),
  deleteMessage: (messageId) => request('DELETE', `/api/messages/${enc(messageId)}`),
}
