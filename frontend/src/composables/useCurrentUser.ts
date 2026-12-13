// Current user from GET /api/auth/me, until the session store exists.

import { readonly, ref, type Ref } from 'vue'
import { getMe } from '../api/auth'
import type { Me } from '../types'

const me = ref<Me | null>(null)
let loading: Promise<void> | null = null

/** Null until loaded, or when there is no session. */
export function useCurrentUser(): Readonly<Ref<Me | null>> {
  loading ??= getMe()
    .then((user) => {
      me.value = user
    })
    .catch(() => {
      loading = null // no session yet: try again on next use
    })
  return readonly(me)
}
