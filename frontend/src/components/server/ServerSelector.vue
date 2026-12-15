<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { errorMessage } from '../../api/errors'
import BaseButton from '../base/BaseButton.vue'
import BaseInput from '../base/BaseInput.vue'
import BaseModal from '../base/BaseModal.vue'
import { useChatStore } from '../../stores/chat'
import type { Server } from '../../types'

const props = defineProps<{
  servers: Server[]
  server: Server | null
}>()

const emit = defineEmits<{
  selectServer: [serverId: string]
  serverLeft: []
}>()

type Dialog = 'create' | 'join' | 'invite' | 'leave' | null

const chat = useChatStore()
const root = ref<HTMLElement | null>(null)
const inviteInput = ref<HTMLInputElement | null>(null)
const menuOpen = ref(false)
const dialog = ref<Dialog>(null)
const dialogOpen = computed({
  get: () => dialog.value !== null,
  set: (open: boolean) => {
    if (!open) dialog.value = null
  },
})
const dialogTitle = computed(() => {
  switch (dialog.value) {
    case 'create':
      return 'Créer un serveur'
    case 'join':
      return 'Rejoindre un serveur'
    case 'invite':
      return 'Inviter des membres'
    case 'leave':
      return 'Quitter le serveur'
    default:
      return ''
  }
})

const serverName = ref('')
const serverError = ref<string>()
const inviteCode = ref('')
const inviteError = ref<string>()
const inviteUrl = ref('')
const inviteRequestError = ref<string | null>(null)
const copied = ref(false)
const leaveError = ref<string | null>(null)
const busy = ref(false)

function openDialog(kind: Exclude<Dialog, null>): void {
  menuOpen.value = false
  dialog.value = kind
  serverError.value = undefined
  inviteError.value = undefined
  inviteRequestError.value = null
  leaveError.value = null
}

function closeDialog(): void {
  dialog.value = null
}

function selectServer(serverId: string): void {
  menuOpen.value = false
  emit('selectServer', serverId)
}

async function createServer(): Promise<void> {
  const name = serverName.value.trim()
  if (!name || name.length > 50) {
    serverError.value = 'Le nom doit contenir de 1 à 50 caractères.'
    return
  }

  busy.value = true
  serverError.value = undefined
  try {
    const server = await chat.createServer(name)
    serverName.value = ''
    closeDialog()
    emit('selectServer', server.id)
  } catch (error) {
    serverError.value = errorMessage(error)
  } finally {
    busy.value = false
  }
}

async function joinServer(): Promise<void> {
  const code = inviteCode.value.trim()
  if (!code) {
    inviteError.value = 'Saisissez un code d’invitation.'
    return
  }

  busy.value = true
  inviteError.value = undefined
  try {
    const server = await chat.joinServer(code)
    inviteCode.value = ''
    closeDialog()
    emit('selectServer', server.id)
  } catch (error) {
    inviteError.value = errorMessage(error)
  } finally {
    busy.value = false
  }
}

async function generateInvite(): Promise<void> {
  const serverId = props.server?.id
  if (!serverId) return

  busy.value = true
  inviteRequestError.value = null
  inviteUrl.value = ''
  copied.value = false
  try {
    const invite = await chat.createInvite(serverId)
    inviteUrl.value = new URL(`/invite/${encodeURIComponent(invite.code)}`, window.location.origin).href
  } catch (error) {
    inviteRequestError.value = errorMessage(error)
  } finally {
    busy.value = false
  }
}

function openInviteDialog(): void {
  openDialog('invite')
  void generateInvite()
}

async function copyInvite(): Promise<void> {
  if (!inviteUrl.value) return
  try {
    await navigator.clipboard.writeText(inviteUrl.value)
    copied.value = true
    inviteRequestError.value = null
  } catch {
    inviteRequestError.value = 'Copie impossible. Sélectionnez et copiez le lien manuellement.'
  }
}

async function leaveServer(): Promise<void> {
  const serverId = props.server?.id
  if (!serverId) return

  busy.value = true
  leaveError.value = null
  try {
    await chat.leaveServer(serverId)
    closeDialog()
    emit('serverLeft')
  } catch (error) {
    leaveError.value = errorMessage(error)
  } finally {
    busy.value = false
  }
}

function handleDocumentClick(event: MouseEvent): void {
  if (event.target instanceof Node && !root.value?.contains(event.target)) menuOpen.value = false
}

function handleKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape') menuOpen.value = false
}

onMounted(() => document.addEventListener('click', handleDocumentClick))
onBeforeUnmount(() => document.removeEventListener('click', handleDocumentClick))
</script>

<template>
  <div ref="root" class="server-selector-wrap" @keydown="handleKeydown">
    <button
      class="server-selector"
      type="button"
      aria-haspopup="menu"
      :aria-expanded="menuOpen"
      @click="menuOpen = !menuOpen"
    >
      <span class="name">{{ server?.name ?? 'Mes serveurs' }}</span>
      <span class="chevron" aria-hidden="true">⌄</span>
    </button>

    <div v-if="menuOpen" class="menu" role="menu" aria-label="Serveurs et actions">
      <p class="menu-heading">Serveurs rejoints</p>
      <p v-if="servers.length === 0" class="empty">Aucun serveur rejoint.</p>
      <button
        v-for="joinedServer in servers"
        :key="joinedServer.id"
        class="menu-item server-item"
        :class="{ active: joinedServer.id === server?.id }"
        type="button"
        role="menuitem"
        @click="selectServer(joinedServer.id)"
      >
        <span>{{ joinedServer.name }}</span>
        <span class="role">{{ joinedServer.role === 'admin' ? 'Admin' : 'Membre' }}</span>
      </button>

      <div class="divider" />
      <button class="menu-item" type="button" role="menuitem" @click="openDialog('create')">
        Créer un serveur
      </button>
      <button class="menu-item" type="button" role="menuitem" @click="openDialog('join')">
        Rejoindre avec un code
      </button>
      <template v-if="server">
        <div class="divider" />
        <button class="menu-item" type="button" role="menuitem" @click="openInviteDialog">
          Inviter des membres
        </button>
        <button class="menu-item danger" type="button" role="menuitem" @click="openDialog('leave')">
          Quitter le serveur
        </button>
      </template>
    </div>

    <BaseModal v-model:open="dialogOpen" :title="dialogTitle">
      <form
        v-if="dialog === 'create'"
        id="create-server-form"
        class="dialog-form"
        @submit.prevent="createServer"
      >
        <BaseInput
          v-model="serverName"
          label="Nom du serveur"
          hint="1 à 50 caractères."
          :error="serverError"
          maxlength="50"
          required
          autofocus
          @update:model-value="serverError = undefined"
        />
      </form>

      <form
        v-else-if="dialog === 'join'"
        id="join-server-form"
        class="dialog-form"
        @submit.prevent="joinServer"
      >
        <BaseInput
          v-model="inviteCode"
          label="Code d’invitation"
          hint="Saisissez le code reçu."
          :error="inviteError"
          maxlength="8"
          required
          autofocus
          @update:model-value="inviteError = undefined"
        />
      </form>

      <div v-else-if="dialog === 'invite'" class="dialog-form">
        <p>Le lien est valable sept jours et peut être utilisé plusieurs fois.</p>
        <p v-if="busy" role="status">Génération du lien…</p>
        <template v-else-if="inviteUrl">
          <label for="invite-url">Lien d’invitation</label>
          <input
            id="invite-url"
            ref="inviteInput"
            :value="inviteUrl"
            readonly
            @focus="inviteInput?.select()"
          />
          <p v-if="inviteRequestError" class="error" role="alert">
            {{ inviteRequestError }}
          </p>
          <p v-if="copied" class="success" role="status">Lien copié.</p>
        </template>
        <p v-else-if="inviteRequestError" class="error" role="alert">
          {{ inviteRequestError }}
        </p>
      </div>

      <div v-else-if="dialog === 'leave'" class="dialog-form">
        <p v-if="server?.role === 'admin'" class="warning">
          Vous êtes administrateur : quitter supprimera définitivement le serveur, ses membres,
          ses channels et ses messages.
        </p>
        <p v-else>Vous ne serez plus membre de ce serveur.</p>
        <p v-if="leaveError" class="error" role="alert">{{ leaveError }}</p>
      </div>

      <template #actions>
        <BaseButton :disabled="busy" @click="closeDialog">Annuler</BaseButton>
        <BaseButton
          v-if="dialog === 'create'"
          form="create-server-form"
          type="submit"
          variant="primary"
          :loading="busy"
        >
          Créer
        </BaseButton>
        <BaseButton
          v-else-if="dialog === 'join'"
          form="join-server-form"
          type="submit"
          variant="primary"
          :loading="busy"
        >
          Rejoindre
        </BaseButton>
        <BaseButton
          v-else-if="dialog === 'invite'"
          variant="primary"
          :disabled="busy || !inviteUrl"
          @click="copyInvite"
        >
          Copier le lien
        </BaseButton>
        <BaseButton
          v-else-if="dialog === 'leave'"
          variant="danger"
          :loading="busy"
          @click="leaveServer"
        >
          Quitter
        </BaseButton>
      </template>
    </BaseModal>
  </div>
</template>

<style scoped>
.server-selector-wrap {
  position: relative;
}

.server-selector {
  display: flex;
  align-items: center;
  justify-content: space-between;
  width: 100%;
  height: var(--header-h);
  padding: 0 var(--gap);
  border-bottom: var(--border);
  font-size: 1.1rem;
  font-weight: 600;
}

.name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.chevron {
  line-height: 0.5;
  font-size: 1.4rem;
}

.menu {
  position: absolute;
  z-index: 3;
  top: calc(100% + 4px);
  /* As wide as the column, which clips anything wider. */
  right: 8px;
  left: 8px;
  display: flex;
  max-height: min(70vh, 480px);
  flex-direction: column;
  overflow-y: auto;
  padding: 6px;
  border: var(--border);
  border-radius: var(--radius);
  background: var(--bg);
  box-shadow: 0 8px 24px rgb(0 0 0 / 12%);
}

.menu-heading,
.empty {
  padding: 8px;
  color: var(--fg-muted);
  font-size: 0.85rem;
}

.menu-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--gap);
  width: 100%;
  padding: 9px 8px;
  border-radius: var(--radius);
  text-align: left;
}

.menu-item:hover,
.menu-item.active {
  background: var(--bg-muted);
}

.role {
  color: var(--fg-muted);
  font-size: 0.8rem;
}

.divider {
  height: 1px;
  margin: 5px 0;
  background: var(--border-color);
}

.danger {
  color: var(--danger);
}

.dialog-form {
  display: flex;
  flex-direction: column;
  gap: var(--gap);
}

.dialog-form input[readonly] {
  width: 100%;
  padding: 8px;
  border: var(--border);
  border-radius: var(--radius);
  background: var(--bg-muted);
  color: var(--fg);
  font: inherit;
}

.warning,
.error {
  color: var(--danger);
}

.success {
  color: var(--accent);
}
</style>
