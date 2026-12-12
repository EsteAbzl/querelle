// Shapes returned by the API (docs/api/).

/** Current user, from GET /api/auth/me. */
export interface Me {
  id: string
  /** null until the user has picked a username. */
  username: string | null
  created_at: string
}

/** From POST /api/auth/refresh. */
export interface TokenResponse {
  access_token: string
  token_type: 'Bearer'
  /** Lifetime in seconds. */
  expires_in: number
}

/** From POST /api/auth/demo/login: the front then asks for a username. */
export interface DemoLoginResponse {
  needs_username: boolean
}

export interface Server {
  id: string
  name: string
}

export interface Channel {
  id: string
  server_id: string
  name: string
  created_at: string
}

export type Role = 'admin' | 'user'

export interface Member {
  user_id: string
  username: string
  role: Role
}

export interface Message {
  id: string
  server_id: string
  channel_id: string
  author_id: string
  author_username: string
  content: string
  created_at: string
}

/** From POST /api/servers/{id}/invites. */
export interface Invite {
  code: string
}

/**
 * Events relayed by realtime as `{ "op": "event", type, data }` (docs/api/realtime.md).
 * The store applies them with `applyEvent`.
 */
export type ChatEvent =
  | { type: 'message.created'; data: Message }
  | { type: 'message.deleted'; data: { id: string; server_id: string; channel_id: string } }
  | {
      type: 'member.added'
      data: { server_id: string; user_id: string; username: string; role: Role }
    }
  | { type: 'member.removed'; data: { server_id: string; user_id: string } }
  | {
      type: 'channel.created'
      data: { server_id: string; channel_id: string; name: string; created_at: string }
    }
  | { type: 'channel.renamed'; data: { server_id: string; channel_id: string; name: string } }
  /**
   * Documented as never relayed (realtime sends `unsubscribed` instead), but the
   * relay does not filter it yet (feat/realtime-subscriptions): handled defensively.
   */
  | { type: 'server.deleted'; data: { server_id: string } }
