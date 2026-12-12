<script setup lang="ts">
import { onMounted, useId, useTemplateRef, watch } from 'vue'

// Native <dialog> opened with showModal(): the browser traps focus, makes the
// rest of the page inert and closes it on Escape.
const open = defineModel<boolean>('open', { required: true })
defineProps<{ title: string }>()

const dialog = useTemplateRef<HTMLDialogElement>('dialog')
const titleId = useId()
let opener: HTMLElement | null = null

function sync(isOpen: boolean) {
  const el = dialog.value
  if (!el) return
  if (isOpen && !el.open) {
    opener = document.activeElement instanceof HTMLElement ? document.activeElement : null
    el.showModal()
  } else if (!isOpen && el.open) {
    el.close()
  }
}

watch(open, sync)
onMounted(() => sync(open.value))

// Fired for every way of closing: Escape, close button, backdrop, v-model.
function onClose() {
  open.value = false
  opener?.focus()
  opener = null
}

// The dialog has no padding, so a click whose target is the dialog itself hit the backdrop.
function onClick(event: MouseEvent) {
  if (event.target === dialog.value) open.value = false
}
</script>

<template>
  <dialog
    ref="dialog"
    class="base-modal"
    :aria-labelledby="titleId"
    @close="onClose"
    @click="onClick"
  >
    <div class="content">
      <header class="header">
        <h2 :id="titleId">{{ title }}</h2>
        <button class="close" type="button" aria-label="Fermer" @click="open = false">
          <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true">
            <path d="M6 6l12 12M18 6 6 18" stroke="currentColor" stroke-width="2" />
          </svg>
        </button>
      </header>
      <slot />
      <footer v-if="$slots.actions" class="actions">
        <slot name="actions" />
      </footer>
    </div>
  </dialog>
</template>

<style scoped>
.base-modal {
  padding: 0;
  border: var(--border);
  border-radius: var(--radius);
  background: var(--bg);
  color: var(--fg);
  width: min(28rem, calc(100vw - 2 * var(--gap)));
}

.base-modal::backdrop {
  background: rgb(0 0 0 / 0.4);
}

.content {
  display: flex;
  flex-direction: column;
  gap: var(--gap);
  padding: calc(2 * var(--gap));
}

.header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

h2 {
  font-size: 1.125rem;
}

.close {
  display: flex;
  color: var(--fg-muted);
}

.actions {
  display: flex;
  justify-content: flex-end;
  gap: var(--gap);
}
</style>
