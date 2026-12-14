import { defineStore } from 'pinia'
import { ref } from 'vue'
import { demoLogin, getMe, logout as logoutApi, restoreSession, updateUsername } from '../api/auth'
import { errorMessage } from '../api/errors'
import type { Me } from '../types'

export type SessionStatus = 'unknown' | 'anonymous' | 'authenticated'

export const useSessionStore = defineStore('session', () => {
  const me = ref<Me | null>(null)
  const status = ref<SessionStatus>('unknown')
  const restoreError = ref<string | null>(null)
  let restoring: Promise<void> | null = null

  async function restore(): Promise<void> {
    if (status.value !== 'unknown') return

    restoring ??= (async () => {
      try {
        if (!(await restoreSession())) {
          status.value = 'anonymous'
          return
        }
        me.value = await getMe()
        status.value = 'authenticated'
      } catch (error) {
        me.value = null
        status.value = 'anonymous'
        restoreError.value = errorMessage(error)
      }
    })()

    await restoring
  }

  async function loginDemo(): Promise<void> {
    restoreError.value = null
    await demoLogin()
    me.value = await getMe()
    status.value = 'authenticated'
  }

  async function setUsername(username: string): Promise<void> {
    me.value = await updateUsername(username)
    status.value = 'authenticated'
  }

  async function logout(): Promise<void> {
    try {
      await logoutApi()
    } finally {
      me.value = null
      status.value = 'anonymous'
      restoreError.value = null
    }
  }

  function expire(): void {
    me.value = null
    status.value = 'anonymous'
  }

  return { me, status, restoreError, restore, loginDemo, setUsername, logout, expire }
})
