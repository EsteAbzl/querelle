// Transient notifications (toasts), shown by ToastHost.
//
// Minimal version for the realtime notices: A4 extends it (ApiError toasts,
// errorHandler) without changing notify().

import { defineStore } from 'pinia'
import { ref } from 'vue'

export type ToastKind = 'info' | 'error'

export interface Toast {
  id: number
  kind: ToastKind
  text: string
}

const DURATION_MS = 6_000

export const useUiStore = defineStore('ui', () => {
  const toasts = ref<Toast[]>([])
  let nextId = 1

  function notify(toast: { kind?: ToastKind; text: string }): void {
    const id = nextId++
    toasts.value.push({ id, kind: toast.kind ?? 'info', text: toast.text })
    setTimeout(() => dismiss(id), DURATION_MS)
  }

  function dismiss(id: number): void {
    toasts.value = toasts.value.filter((toast) => toast.id !== id)
  }

  return { toasts, notify, dismiss }
})
