// WebSocket client for the realtime gateway (docs/api/realtime.md).
//
// The socket only carries control messages (auth, subscribe, unsubscribe) and
// pushed events: every write goes through REST (ADR-0005). This module knows
// nothing about Vue or the stores: stores/realtime.ts wires it to the chat store.
//
// Lifecycle (arc42 §6.2):
// - open /ws, send `auth` at once (the gateway closes after 5 s without it);
// - send a fresh token before the current one expires (else close 4002);
// - subscribe to the wanted servers; the history is loaded after `subscribed`;
// - on close, reconnect: refresh first for 4001/4002, exponential backoff
//   otherwise. Events sent meanwhile are lost (Redis Pub/Sub is at-most-once):
//   the caller catches up from the history on the next `subscribed`.

import type { ChatEvent } from '../types'
import { expireSession, getAccessToken, onAccessTokenChange, refreshAccessToken } from './client'

// ---- Protocol ---------------------------------------------------------------

export type ClientMessage =
  | { op: 'auth'; token: string }
  | { op: 'subscribe'; server_id: string }
  | { op: 'unsubscribe'; server_id: string }

export type ServerMessage =
  | { op: 'subscribed'; server_id: string }
  | { op: 'unsubscribed'; server_id: string; reason: 'requested' | 'removed' }
  | ({ op: 'event' } & ChatEvent)
  | {
      op: 'error'
      code: 'forbidden' | 'unavailable' | 'bad_request'
      /** null when the error is not about a server (bad_request). */
      server_id: string | null
    }

export const CloseCode = {
  NORMAL: 1000,
  GOING_AWAY: 1001,
  ABNORMAL: 1006,
  TRY_AGAIN_LATER: 1013,
  AUTH_REQUIRED: 4001,
  TOKEN_EXPIRED: 4002,
  REDIS_LOST: 4003,
  USER_CHANGED: 4004,
} as const

/**
 * - `idle`: not started (no session);
 * - `connecting`: first connection;
 * - `connected`: socket open and token sent;
 * - `reconnecting`: connection lost, waiting before or during a new attempt.
 */
export type ConnectionStatus = 'idle' | 'connecting' | 'connected' | 'reconnecting'

export interface RealtimeHandlers {
  onStatus(status: ConnectionStatus): void
  onEvent(event: ChatEvent): void
  /** Subscription confirmed: from now on, events of this server arrive. */
  onSubscribed(serverId: string): void
  /** Left, kicked or server deleted: the server must disappear. */
  onRemoved(serverId: string): void
  /** Subscribe refused: the user is not a member. */
  onForbidden(serverId: string): void
}

// ---- Timings ------------------------------------------------------------------

const BACKOFF_MIN_MS = 1_000
const BACKOFF_MAX_MS = 30_000
/** A connection that lasts this long resets the backoff. */
const STABLE_AFTER_MS = 10_000
/** Renew the token this long before it expires (at most a quarter of its lifetime). */
const RENEW_MARGIN_MS = 60_000
const RENEW_RETRY_MS = 5_000

/** Exponential delay with ±20 % jitter, so clients do not all come back at once. */
function backoff(attempt: number): number {
  const base = Math.min(BACKOFF_MAX_MS, BACKOFF_MIN_MS * 2 ** attempt)
  return Math.round(base * (0.8 + Math.random() * 0.4))
}

/** `exp` and `iat` of a JWT, in seconds. The signature is the gateway's business. */
function tokenTimes(token: string): { exp: number; iat: number } | null {
  try {
    const payload = token.split('.')[1]!.replace(/-/g, '+').replace(/_/g, '/')
    const { exp, iat } = JSON.parse(atob(payload)) as {
      exp?: unknown
      iat?: unknown
    }
    if (typeof exp !== 'number') return null
    return { exp, iat: typeof iat === 'number' ? iat : exp - 15 * 60 }
  } catch {
    return null
  }
}

function socketUrl(): string {
  const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:'
  return `${protocol}//${location.host}/ws`
}

// ---- Connection ---------------------------------------------------------------

export class RealtimeConnection {
  private readonly handlers: RealtimeHandlers
  private started = false
  /** Bumped by connect(): an open() from a previous session gives up. */
  private generation = 0
  private socket: WebSocket | null = null
  private status: ConnectionStatus = 'idle'

  /** Servers the app wants to follow: subscribed again after each reconnection. */
  private readonly wanted = new Set<string>()
  /** Confirmed on the current socket. */
  private readonly subscribed = new Set<string>()
  private readonly waiters = new Map<string, Set<(subscribed: boolean) => void>>()

  private attempts = 0
  /** A 4001 right after a fresh token would loop: the next one waits. */
  private authRetried = false
  private reconnectTimer: ReturnType<typeof setTimeout> | null = null
  private refreshOnReconnect = false
  private renewTimer: ReturnType<typeof setTimeout> | null = null
  private stableTimer: ReturnType<typeof setTimeout> | null = null
  /** Subscribe retries after `unavailable` (chat did not answer the gateway). */
  private readonly retries = new Map<
    string,
    { timer: ReturnType<typeof setTimeout> | null; attempt: number }
  >()
  private stopTokenListener: (() => void) | null = null

  constructor(handlers: RealtimeHandlers) {
    this.handlers = handlers
  }

  /** Opens the connection and keeps it open until disconnect(). */
  connect(): void {
    if (this.started) return
    this.started = true
    this.generation++
    this.stopTokenListener = onAccessTokenChange((token) => this.tokenChanged(token))
    window.addEventListener('online', this.retryNow)
    document.addEventListener('visibilitychange', this.retryNow)
    this.setStatus('connecting')
    void this.open(false)
  }

  /** Closes the connection for good (logout) and forgets the subscriptions. */
  disconnect(): void {
    if (!this.started) return
    this.started = false
    this.stopTokenListener?.()
    this.stopTokenListener = null
    window.removeEventListener('online', this.retryNow)
    document.removeEventListener('visibilitychange', this.retryNow)
    this.clearTimers()
    for (const serverId of [...this.retries.keys()]) this.cancelRetry(serverId)
    const socket = this.socket
    this.socket = null
    socket?.close(CloseCode.NORMAL)
    this.subscribed.clear()
    for (const serverId of this.wanted) this.settle(serverId, false)
    this.wanted.clear()
    this.attempts = 0
    this.authRetried = false
    this.setStatus('idle')
  }

  /** Follows a server's events. Idempotent; kept across reconnections. */
  subscribe(serverId: string): void {
    if (this.wanted.has(serverId)) return
    this.wanted.add(serverId)
    this.send({ op: 'subscribe', server_id: serverId })
  }

  unsubscribe(serverId: string): void {
    if (!this.wanted.delete(serverId)) return
    this.subscribed.delete(serverId)
    this.cancelRetry(serverId)
    this.settle(serverId, false)
    this.send({ op: 'unsubscribe', server_id: serverId })
  }

  /**
   * Resolves to true once the server is subscribed, false on refusal, on
   * unsubscribe or after timeoutMs (gateway unreachable: load without waiting).
   */
  waitSubscribed(serverId: string, timeoutMs: number): Promise<boolean> {
    if (this.subscribed.has(serverId)) return Promise.resolve(true)
    if (!this.started || !this.wanted.has(serverId)) return Promise.resolve(false)
    return new Promise((resolve) => {
      const waiters = this.waiters.get(serverId) ?? new Set()
      this.waiters.set(serverId, waiters)
      const done = (subscribed: boolean) => {
        clearTimeout(timer)
        waiters.delete(done)
        resolve(subscribed)
      }
      const timer = setTimeout(() => done(false), timeoutMs)
      waiters.add(done)
    })
  }

  // ---- Socket -----------------------------------------------------------------

  private async open(refreshFirst: boolean): Promise<void> {
    const generation = this.generation
    const stale = () => !this.started || generation !== this.generation
    let token: string | null
    try {
      token = refreshFirst
        ? await refreshAccessToken()
        : (getAccessToken() ?? (await refreshAccessToken()))
    } catch {
      // Auth unreachable (network, 5xx): try again later.
      if (stale()) return
      this.scheduleReconnect(backoff(this.attempts++), refreshFirst)
      return
    }
    if (stale()) return // disconnected meanwhile
    if (token === null) {
      expireSession() // the refresh cookie is no longer valid
      return
    }

    const socket = new WebSocket(socketUrl())
    this.socket = socket
    socket.onopen = () => {
      if (socket !== this.socket) return
      // Re-read: the token may have been refreshed while the socket was opening.
      const current = getAccessToken() ?? token
      this.send({ op: 'auth', token: current })
      this.scheduleRenewal(current)
      for (const serverId of this.wanted) this.send({ op: 'subscribe', server_id: serverId })
      this.stableTimer = setTimeout(() => {
        this.attempts = 0
        this.authRetried = false
      }, STABLE_AFTER_MS)
      this.setStatus('connected')
    }
    socket.onmessage = (message) => {
      if (socket === this.socket) this.receive(message.data)
    }
    socket.onclose = (event) => {
      if (socket !== this.socket) return
      this.socket = null
      this.subscribed.clear()
      this.clearTimers()
      this.closed(event.code)
    }
  }

  private closed(code: number): void {
    if (!this.started) return
    if (code === CloseCode.AUTH_REQUIRED || code === CloseCode.TOKEN_EXPIRED) {
      // Get a fresh token and come back at once, unless that already failed.
      const delay = this.authRetried ? backoff(this.attempts++) : 0
      this.authRetried = true
      this.scheduleReconnect(delay, true)
      return
    }
    // 4003 (Redis lost), 4004 (other user), 1013 (try again later or too slow),
    // 1001 / 1006 (gateway restart, network): back off, then catch up.
    this.scheduleReconnect(backoff(this.attempts++), false)
  }

  private scheduleReconnect(delay: number, refreshFirst: boolean): void {
    this.setStatus('reconnecting')
    this.refreshOnReconnect = refreshFirst
    this.reconnectTimer = setTimeout(() => {
      this.reconnectTimer = null
      void this.open(refreshFirst)
    }, delay)
  }

  /** Back online, or the tab is visible again: no need to wait for the backoff. */
  private readonly retryNow = (): void => {
    if (document.visibilityState !== 'visible' || this.reconnectTimer === null) return
    clearTimeout(this.reconnectTimer)
    this.reconnectTimer = null
    void this.open(this.refreshOnReconnect)
  }

  private send(message: ClientMessage): void {
    if (this.socket?.readyState === WebSocket.OPEN) this.socket.send(JSON.stringify(message))
  }

  private receive(raw: unknown): void {
    let message: ServerMessage
    try {
      message = JSON.parse(String(raw)) as ServerMessage
    } catch {
      console.error('realtime: unreadable message', raw)
      return
    }
    switch (message.op) {
      case 'subscribed':
        if (!this.wanted.has(message.server_id)) return // unsubscribed meanwhile
        this.subscribed.add(message.server_id)
        this.cancelRetry(message.server_id)
        this.settle(message.server_id, true)
        this.handlers.onSubscribed(message.server_id)
        break
      case 'unsubscribed':
        this.subscribed.delete(message.server_id)
        if (message.reason === 'removed') this.drop(message.server_id, this.handlers.onRemoved)
        break
      case 'event':
        this.handlers.onEvent({
          type: message.type,
          data: message.data,
        } as ChatEvent)
        break
      case 'error':
        this.failed(message.code, message.server_id)
        break
    }
  }

  private failed(code: 'forbidden' | 'unavailable' | 'bad_request', serverId: string | null): void {
    if (code === 'bad_request' || serverId === null) {
      console.error('realtime: request rejected', code)
      return
    }
    if (code === 'forbidden') {
      this.drop(serverId, this.handlers.onForbidden)
      return
    }
    // unavailable: the gateway could not ask chat. Existing subscriptions go on;
    // retry this one later.
    // The attempt count is kept until `subscribed`, so the delay grows.
    if (!this.wanted.has(serverId)) return
    const retry = this.retries.get(serverId) ?? { timer: null, attempt: 0 }
    if (retry.timer !== null) return
    this.retries.set(serverId, retry)
    retry.timer = setTimeout(() => {
      retry.timer = null
      if (this.wanted.has(serverId)) this.send({ op: 'subscribe', server_id: serverId })
    }, backoff(retry.attempt++))
  }

  /** The gateway will not send this server's events any more. */
  private drop(serverId: string, notify: (serverId: string) => void): void {
    const wanted = this.wanted.delete(serverId)
    this.cancelRetry(serverId)
    this.settle(serverId, false)
    if (wanted) notify(serverId)
  }

  // ---- Token --------------------------------------------------------------------

  /** Any refresh (timer, HTTP 401 retry, username change): send it on the socket. */
  private tokenChanged(token: string | null): void {
    if (token === null || this.socket?.readyState !== WebSocket.OPEN) return
    this.send({ op: 'auth', token })
    this.scheduleRenewal(token)
  }

  private scheduleRenewal(token: string): void {
    if (this.renewTimer !== null) clearTimeout(this.renewTimer)
    this.renewTimer = null
    const times = tokenTimes(token)
    if (!times) return // unreadable: the gateway will close with 4002, then we refresh
    const lifetime = (times.exp - times.iat) * 1000
    const margin = Math.min(RENEW_MARGIN_MS, lifetime / 4)
    this.renewTimer = setTimeout(() => this.renew(), times.exp * 1000 - margin - Date.now())
  }

  private renew(): void {
    this.renewTimer = null
    refreshAccessToken().then(
      // A new token reaches tokenChanged through the listener.
      (token) => {
        if (token === null && this.started) expireSession()
      },
      () => {
        // Auth unreachable: try again while the token is still valid.
        if (this.started) this.renewTimer = setTimeout(() => this.renew(), RENEW_RETRY_MS)
      },
    )
  }

  // ---- Helpers ------------------------------------------------------------------

  private settle(serverId: string, subscribed: boolean): void {
    for (const waiter of this.waiters.get(serverId) ?? []) waiter(subscribed)
    this.waiters.delete(serverId)
  }

  private cancelRetry(serverId: string): void {
    const retry = this.retries.get(serverId)
    if (retry?.timer != null) clearTimeout(retry.timer)
    this.retries.delete(serverId)
  }

  private clearTimers(): void {
    for (const timer of [this.reconnectTimer, this.renewTimer, this.stableTimer]) {
      if (timer !== null) clearTimeout(timer)
    }
    this.reconnectTimer = this.renewTimer = this.stableTimer = null
  }

  private setStatus(status: ConnectionStatus): void {
    if (status === this.status) return
    this.status = status
    this.handlers.onStatus(status)
  }
}
