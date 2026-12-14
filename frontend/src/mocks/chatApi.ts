import type { ChatApi } from '../api/chat'
import { channels, members, messages, server } from './data'

function unsupported(): never {
  throw new Error("Cette action n'est pas disponible avec les données de démonstration.")
}

export const mockChatApi: ChatApi = {
  listServers: async () => [{ ...server }],
  createServer: async () => unsupported(),
  joinServer: async () => unsupported(),
  leaveServer: async () => unsupported(),
  createInvite: async () => unsupported(),

  listMembers: async (serverId) =>
    serverId === server.id ? members.map((member) => ({ ...member })) : [],
  kickMember: async () => unsupported(),

  listChannels: async (serverId) =>
    serverId === server.id ? channels.map((channel) => ({ ...channel })) : [],
  createChannel: async () => unsupported(),
  renameChannel: async () => unsupported(),

  listMessages: async (serverId, channelId) =>
    serverId === server.id && channels.some((channel) => channel.id === channelId)
      ? messages.map((message) => ({ ...message }))
      : [],
  sendMessage: async () => unsupported(),
  deleteMessage: async () => unsupported(),
}
