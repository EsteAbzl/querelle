// Auth service routes (docs/api/auth.md).

import type { DemoLoginResponse, Me } from '../types'
import { refreshAccessToken, request, setAccessToken } from './client'

/** Full-page navigation: Google redirects back to the app with the refresh cookie set. */
export const GOOGLE_LOGIN_URL = '/api/auth/google/login'

/**
 * Only when AUTH_DEMO_LOGIN=true. Without a username, creates a throwaway account;
 * with one, logs into that demo account (alice, bob: created by the auth seed).
 * Then opens a session.
 */
export async function demoLogin(username?: string): Promise<DemoLoginResponse> {
  const result = await request<DemoLoginResponse>('POST', '/api/auth/demo/login', {
    auth: false,
    body: username === undefined ? undefined : { username },
  })
  await refreshAccessToken()
  return result
}

/** Restores the session from the refresh cookie. Resolves to false when there is none. */
export async function restoreSession(): Promise<boolean> {
  return (await refreshAccessToken()) !== null
}

export async function logout(): Promise<void> {
  try {
    await request<void>('POST', '/api/auth/logout', { auth: false })
  } finally {
    // The access token stays valid until it expires: forget it (docs/api/auth.md).
    setAccessToken(null)
  }
}

export function getMe(): Promise<Me> {
  return request<Me>('GET', '/api/auth/me')
}

/**
 * 3 to 32 characters among A-Z a-z 0-9 _ -. Fails with 409 if taken, 422 if invalid.
 * The access token keeps the old username: refresh it so the WebSocket and other
 * services see the new one (ADR-0008).
 */
export async function updateUsername(username: string): Promise<Me> {
  const me = await request<Me>('PATCH', '/api/auth/me', { body: { username } })
  await refreshAccessToken()
  return me
}
