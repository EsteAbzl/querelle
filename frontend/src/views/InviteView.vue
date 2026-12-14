<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { errorMessage } from '../api/errors'
import BaseButton from '../components/base/BaseButton.vue'
import { useChatStore } from '../stores/chat'

const route = useRoute()
const router = useRouter()
const chat = useChatStore()
const joining = ref(false)
const joinError = ref<string | null>(null)
const code = computed(() => String(route.params.code))

async function joinServer(): Promise<void> {
  joining.value = true
  joinError.value = null
  try {
    const server = await chat.joinServer(code.value)
    await chat.openServer(server.id)
    await router.replace({ name: 'home' })
  } catch (error) {
    joinError.value = errorMessage(error)
  } finally {
    joining.value = false
  }
}
</script>

<template>
  <main class="invite-page">
    <section class="invite-card" aria-labelledby="invite-title">
      <p class="brand">Querelle</p>
      <h1 id="invite-title">Invitation à un serveur</h1>
      <p>Code d’invitation : <strong>{{ code }}</strong></p>
      <p v-if="joinError" class="error" role="alert">{{ joinError }}</p>
      <BaseButton variant="primary" :loading="joining" @click="joinServer">
        Rejoindre le serveur
      </BaseButton>
      <RouterLink :to="{ name: 'home' }">Annuler</RouterLink>
    </section>
  </main>
</template>

<style scoped>
.invite-page {
  display: grid;
  min-height: 100dvh;
  place-items: center;
  padding: 24px;
  background: var(--bg-muted);
}

.invite-card {
  display: flex;
  width: min(100%, 420px);
  flex-direction: column;
  gap: 16px;
  padding: 36px;
  border: var(--border);
  border-radius: 12px;
  background: var(--bg);
  box-shadow: 0 12px 36px rgb(0 0 0 / 8%);
}

.brand {
  color: var(--accent);
  font-family: Georgia, 'Times New Roman', serif;
  font-size: 1.4rem;
}

h1 {
  font-size: 1.6rem;
}

.error {
  color: var(--danger);
}

a {
  color: var(--accent);
}

@media (max-width: 480px) {
  .invite-card {
    padding: 28px 22px;
  }
}
</style>
