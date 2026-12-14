<script setup lang="ts">
import { computed, ref } from 'vue'
import { errorMessage } from '../../api/errors'
import { useChatStore } from '../../stores/chat'
import type { Member } from '../../types'
import BaseButton from '../base/BaseButton.vue'
import BaseModal from '../base/BaseModal.vue'
import BaseState from '../base/BaseState.vue'

const props = defineProps<{
  serverId: string | null
  members: Member[]
  loading: boolean
  error: string | null
  isAdmin: boolean
  currentUserId: string | null
}>()
defineEmits<{ retry: [] }>()

const chat = useChatStore()
const selectedMember = ref<Member | null>(null)
const kickError = ref<string | null>(null)
const kicking = ref(false)
const dialogOpen = computed({
  get: () => selectedMember.value !== null,
  set: (open: boolean) => {
    if (!open) selectedMember.value = null
  },
})

function confirmKick(member: Member): void {
  selectedMember.value = member
  kickError.value = null
}

async function kickSelectedMember(): Promise<void> {
  const member = selectedMember.value
  if (!member || !props.serverId) return

  kicking.value = true
  kickError.value = null
  try {
    await chat.kickMember(props.serverId, member.user_id)
    selectedMember.value = null
  } catch (error) {
    kickError.value = errorMessage(error)
  } finally {
    kicking.value = false
  }
}
</script>

<template>
  <section class="member-list" :aria-busy="loading || undefined">
    <h2 class="title">Membres</h2>
    <BaseState :loading :error label="Chargement des membres" @retry="$emit('retry')">
      <ul>
        <li v-for="member in members" :key="member.user_id" class="member">
          <div class="member-info">
            <span>{{ member.username }}{{ member.user_id === currentUserId ? ' (vous)' : '' }}</span>
            <span class="role">{{ member.role === 'admin' ? 'Admin' : 'Membre' }}</span>
          </div>
          <BaseButton
            v-if="isAdmin && member.role !== 'admin' && member.user_id !== currentUserId"
            variant="ghost"
            icon
            :aria-label="`Exclure ${member.username}`"
            :title="`Exclure ${member.username}`"
            @click="confirmKick(member)"
          >
            <span aria-hidden="true">×</span>
          </BaseButton>
        </li>
      </ul>
    </BaseState>

    <BaseModal
      v-model:open="dialogOpen"
      :title="selectedMember ? `Exclure ${selectedMember.username} ?` : 'Exclure un membre'"
    >
      <p>
        {{ selectedMember?.username }} ne pourra plus accéder à ce serveur. La personne pourra le
        rejoindre de nouveau avec une invitation.
      </p>
      <p v-if="kickError" class="error" role="alert">{{ kickError }}</p>
      <template #actions>
        <BaseButton :disabled="kicking" @click="selectedMember = null">Annuler</BaseButton>
        <BaseButton variant="danger" :loading="kicking" @click="kickSelectedMember">
          Exclure
        </BaseButton>
      </template>
    </BaseModal>
  </section>
</template>

<style scoped>
.title {
  display: flex;
  align-items: center;
  height: var(--header-h);
  padding: 0 var(--gap);
  border-bottom: var(--border);
  font-size: 1.1rem;
  font-weight: 600;
}

.member {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--gap);
  padding: 6px var(--gap);
}

.member-info {
  display: flex;
  min-width: 0;
  flex-direction: column;
  overflow: hidden;
}

.member-info > span:first-child {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.role {
  color: var(--fg-muted);
  font-size: 0.8rem;
}

.error {
  margin-top: var(--gap);
  color: var(--danger);
}
</style>
