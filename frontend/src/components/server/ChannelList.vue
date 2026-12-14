<script setup lang="ts">
import { computed, ref } from 'vue'
import { errorMessage } from '../../api/errors'
import BaseButton from '../base/BaseButton.vue'
import BaseInput from '../base/BaseInput.vue'
import BaseModal from '../base/BaseModal.vue'
import { useChatStore } from '../../stores/chat'
import type { Channel, Role } from '../../types'

const props = defineProps<{
  channels: Channel[]
  activeId: string | null
  serverId: string | null
  role: Role | null
}>()
const emit = defineEmits<{ select: [id: string] }>()

type Dialog = 'create' | 'rename' | null

const chat = useChatStore()
const dialog = ref<Dialog>(null)
const dialogOpen = computed({
  get: () => dialog.value !== null,
  set: (open: boolean) => {
    if (!open) dialog.value = null
  },
})
const dialogTitle = computed(() =>
  dialog.value === 'create' ? 'Ajouter un channel' : 'Renommer le channel',
)
const channelName = ref('')
const editingChannel = ref<Channel | null>(null)
const nameError = ref<string>()
const busy = ref(false)

function openCreateDialog(): void {
  dialog.value = 'create'
  editingChannel.value = null
  channelName.value = ''
  nameError.value = undefined
}

function openRenameDialog(channel: Channel): void {
  dialog.value = 'rename'
  editingChannel.value = channel
  channelName.value = channel.name
  nameError.value = undefined
}

function closeDialog(): void {
  dialog.value = null
  editingChannel.value = null
}

async function saveChannel(): Promise<void> {
  const name = channelName.value.trim()
  if (!name || name.length > 30) {
    nameError.value = 'Le nom doit contenir de 1 à 30 caractères.'
    return
  }
  if (dialog.value === 'create' && !props.serverId) {
    nameError.value = 'Aucun serveur actif.'
    return
  }

  busy.value = true
  nameError.value = undefined
  try {
    if (dialog.value === 'create' && props.serverId) {
      const channel = await chat.createChannel(props.serverId, name)
      closeDialog()
      emit('select', channel.id)
    } else if (dialog.value === 'rename' && editingChannel.value) {
      await chat.renameChannel(editingChannel.value.id, name)
      closeDialog()
    }
  } catch (error) {
    nameError.value = errorMessage(error)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="channel-list">
    <ul>
      <li v-for="channel in channels" :key="channel.id" class="channel-row">
        <button
          type="button"
          class="channel"
          :class="{ active: channel.id === activeId }"
          :aria-current="channel.id === activeId ? 'page' : undefined"
          @click="emit('select', channel.id)"
        >
          #{{ channel.name }}
        </button>
        <BaseButton
          v-if="role === 'admin'"
          class="rename"
          variant="ghost"
          icon
          type="button"
          :aria-label="`Renommer #${channel.name}`"
          :title="`Renommer #${channel.name}`"
          @click.stop="openRenameDialog(channel)"
        >
          <svg viewBox="0 0 24 24" width="17" height="17" aria-hidden="true">
            <path
              d="m4 16.5-.8 4.3 4.3-.8L20 7.5 16.5 4 4 16.5Z"
              fill="none"
              stroke="currentColor"
              stroke-linejoin="round"
              stroke-width="1.8"
            />
          </svg>
        </BaseButton>
      </li>
    </ul>

    <BaseButton
      v-if="role === 'admin'"
      class="add-channel"
      variant="ghost"
      @click="openCreateDialog"
    >
      + Ajouter un channel
    </BaseButton>

    <BaseModal v-model:open="dialogOpen" :title="dialogTitle">
      <form id="channel-form" class="channel-form" @submit.prevent="saveChannel">
        <BaseInput
          v-model="channelName"
          label="Nom du channel"
          hint="1 à 30 caractères ; unique dans ce serveur."
          :error="nameError"
          maxlength="30"
          required
          autofocus
          @update:model-value="nameError = undefined"
        />
      </form>
      <template #actions>
        <BaseButton :disabled="busy" @click="closeDialog">Annuler</BaseButton>
        <BaseButton
          form="channel-form"
          type="submit"
          variant="primary"
          :loading="busy"
        >
          {{ dialog === 'create' ? 'Ajouter' : 'Enregistrer' }}
        </BaseButton>
      </template>
    </BaseModal>
  </div>
</template>

<style scoped>
.channel-list {
  display: flex;
  flex-direction: column;
}

.channel-row {
  display: flex;
  align-items: center;
  gap: 2px;
}

.channel {
  min-width: 0;
  flex: 1;
  overflow: hidden;
  padding: 8px var(--gap);
  text-align: left;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: var(--fg-muted);
}

.channel:hover {
  background: var(--bg-hover);
}

.channel.active {
  color: var(--fg);
  background: var(--bg-selected);
  font-weight: 600;
}

.rename {
  margin-right: 4px;
  color: var(--fg-muted);
}

.add-channel {
  align-self: flex-start;
  margin: 4px var(--gap);
  color: var(--fg-muted);
}

.channel-form {
  display: flex;
  flex-direction: column;
  gap: var(--gap);
}
</style>
