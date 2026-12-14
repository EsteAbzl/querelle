<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useSessionStore } from '../stores/session'
import { getThemePreference, setThemePreference, type ThemePreference } from '../theme'
import BaseButton from './base/BaseButton.vue'

defineProps<{ username: string }>()

const router = useRouter()
const session = useSessionStore()
const root = ref<HTMLElement | null>(null)
const open = ref(false)
const theme = ref<ThemePreference>(getThemePreference())
const themeLabel = {
  system: 'Système',
  light: 'Clair',
  dark: 'Sombre',
} as const

function handleDocumentClick(event: MouseEvent): void {
  if (event.target instanceof Node && !root.value?.contains(event.target)) open.value = false
}

function handleKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape') open.value = false
}

function cycleTheme(): void {
  const next: ThemePreference =
    theme.value === 'system' ? 'light' : theme.value === 'light' ? 'dark' : 'system'
  theme.value = next
  setThemePreference(next)
}

async function editUsername(): Promise<void> {
  open.value = false
  await router.push({ name: 'username', query: { edit: '1' } })
}

async function signOut(): Promise<void> {
  open.value = false
  let logoutFailed = false
  try {
    await session.logout()
  } catch {
    logoutFailed = true
  }
  await router.replace({
    name: 'login',
    query: logoutFailed ? { error: 'logout' } : undefined,
  })
}

onMounted(() => document.addEventListener('click', handleDocumentClick))
onBeforeUnmount(() => document.removeEventListener('click', handleDocumentClick))
</script>

<template>
  <div ref="root" class="user-menu-wrap" @keydown="handleKeydown">
    <button
      class="user-menu"
      type="button"
      aria-haspopup="menu"
      :aria-expanded="open"
      @click="open = !open"
    >
      <span>{{ username }}</span>
      <span class="chevron" aria-hidden="true">⌄</span>
    </button>
    <div v-if="open" class="menu" role="menu" aria-label="Menu utilisateur">
      <BaseButton role="menuitem" variant="ghost" @click="editUsername">Modifier le pseudo</BaseButton>
      <BaseButton role="menuitem" variant="ghost" @click="cycleTheme">
        Thème : {{ themeLabel[theme] }}
      </BaseButton>
      <BaseButton role="menuitem" variant="ghost" @click="signOut">Se déconnecter</BaseButton>
    </div>
  </div>
</template>

<style scoped>
.user-menu-wrap {
  position: relative;
}

.user-menu {
  display: flex;
  align-items: center;
  gap: var(--gap);
  font-size: 1.1rem;
  padding: 8px;
  border-radius: var(--radius);
}

.user-menu:hover,
.user-menu[aria-expanded='true'] {
  background: var(--bg-muted);
}

.menu {
  position: absolute;
  z-index: 2;
  top: calc(100% + 6px);
  right: 0;
  display: flex;
  min-width: 200px;
  flex-direction: column;
  padding: 6px;
  border: var(--border);
  border-radius: var(--radius);
  background: var(--bg);
  box-shadow: 0 8px 24px rgb(0 0 0 / 12%);
}

.menu :deep(.base-button) {
  justify-content: flex-start;
}

.chevron {
  line-height: 0.5;
  font-size: 1.4rem;
}
</style>
