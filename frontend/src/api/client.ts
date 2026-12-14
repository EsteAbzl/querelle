// HTTP client for the Querelle API.
//
// URLs are relative: in production the front and the API share the same origin
// behind Traefik (ADR-0009, ADR-0011); in development Vite proxies /api and /ws.
//
// The access token lives in memory only, never in localStorage (arc42 §8). The
// refresh token is an HttpOnly cookie the browser sends to /api/auth by itself.

import type { TokenResponse } from '../types'

const REFRESH_PATH = '/api/auth/refresh'

export class ApiError extends Error {
  readonly status: number
  /** Raw `detail` from the FastAPI response: a string, or a list for 422. */
  readonly detail: unknown

  constructor(status: number, detail: unknown) {
    super(describe(status, detail))
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
  }
}

function describe(status: number, detail: unknown): string {
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    const messages = detail.map((d) => (d as { msg?: unknown })?.msg).filter(Boolean)
    if (messages.length) return messages.join(' ; ')
  }
  return status === 0 ? 'Network error' : `HTTP ${status}`
}

let accessToken: string | null = null
let refreshing: Promise<string | null> | null = null
let sessionExpiredHandler: (() => void) | null = null
const tokenListeners = new Set<(token: string | null) => void>()

export function getAccessToken(): string | null {
  return accessToken
}

export function setAccessToken(token: string | null): void {
  accessToken = token
  for (const listener of tokenListeners) listener(token)
}

/**
 * Called each time the access token changes (refresh, logout). The WebSocket
 * uses it to send the fresh token. Returns a function that removes the listener.
 */
export function onAccessTokenChange(listener: (token: string | null) => void): () => void {
  tokenListeners.add(listener)
  return () => tokenListeners.delete(listener)
}

/** Called once the session is gone (refresh rejected): the app should send the user to login. */
export function onSessionExpired(handler: () => void): void {
  sessionExpiredHandler = handler
}

/** The session is gone: lets the app send the user to login. */
export function expireSession(): void {
  sessionExpiredHandler?.()
}

/**
 * Gets a new access token from the refresh cookie.
 *
 * Single-flight: concurrent callers share the same request. Sending the same
 * refresh token twice would look like a reuse and revoke the session (ADR-0008).
 * Resolves to null when there is no valid session.
 */
export function refreshAccessToken(): Promise<string | null> {
  refreshing ??= (async () => {
    try {
      const response = await fetch(REFRESH_PATH, { method: 'POST' })
      if (response.status === 401) {
        setAccessToken(null)
        return null
      }
      if (!response.ok) return parse<never>(response)
      const data = (await response.json()) as TokenResponse
      setAccessToken(data.access_token)
      return accessToken
    } finally {
      refreshing = null
    }
  })()
  return refreshing
}

export interface RequestOptions {
  /** Sent as JSON. */
  body?: unknown
  /**
   * Adds the access token and retries once after a refresh on 401 (default).
   * false for the session routes, which rely on the refresh cookie.
   */
  auth?: boolean
  signal?: AbortSignal
}

export async function request<T>(
  method: string,
  path: string,
  options: RequestOptions = {},
): Promise<T> {
  const auth = options.auth ?? true
  let response = await send(method, path, options, auth)

  if (response.status === 401 && auth) {
    const token = await refreshAccessToken()
    if (token === null) {
      expireSession()
    } else {
      response = await send(method, path, options, auth)
    }
  }

  return parse<T>(response)
}

async function send(
  method: string,
  path: string,
  { body, signal }: RequestOptions,
  auth: boolean,
): Promise<Response> {
  const headers = new Headers({ Accept: 'application/json' })
  if (body !== undefined) headers.set('Content-Type', 'application/json')
  if (auth && accessToken) headers.set('Authorization', `Bearer ${accessToken}`)

  try {
    return await fetch(path, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      signal,
    })
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error
    throw new ApiError(0, null)
  }
}

async function parse<T>(response: Response): Promise<T> {
  const isJson = response.headers.get('Content-Type')?.includes('application/json')
  const data: unknown =
    response.status === 204 ? undefined : isJson ? await response.json() : await response.text()

  if (!response.ok) {
    const detail = isJson ? (data as { detail?: unknown } | null)?.detail : data
    throw new ApiError(response.status, detail)
  }
  return data as T
}
