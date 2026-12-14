<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { errorMessage } from '../api/errors'
import { GOOGLE_LOGIN_URL } from '../api/auth'
import BaseButton from '../components/base/BaseButton.vue'
import { useSessionStore } from '../stores/session'

const session = useSessionStore()
const router = useRouter()
const route = useRoute()
const loading = ref(false)
const loginError = ref<string | null>(null)

const notice = computed(() => {
  if (route.query.error === 'google') return 'Connexion Google impossible, réessayez.'
  if (route.query.error === 'logout') {
    return 'La session locale est fermée, mais la déconnexion du serveur a échoué.'
  }
  if (route.query.expired === '1') return 'Votre session a expiré. Reconnectez-vous.'
  if (route.query.error === 'restore' && session.restoreError) return session.restoreError
  return null
})

async function loginWithDemo(): Promise<void> {
  loading.value = true
  loginError.value = null
  try {
    await session.loginDemo()
    await router.replace({ name: session.me?.username ? 'home' : 'username' })
  } catch (error) {
    loginError.value = errorMessage(error)
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <main class="auth-page">
    <section class="auth-card" aria-labelledby="login-title">
      <p class="brand">Querelle</p>
      <h1 id="login-title">Bienvenue</h1>
      <p class="intro">Connectez-vous pour retrouver vos conversations.</p>
      <p v-if="notice" class="notice" role="status">{{ notice }}</p>
      <p v-if="loginError" class="error" role="alert">{{ loginError }}</p>
      <a class="google-button" :href="GOOGLE_LOGIN_URL">Se connecter avec Google</a>
      <div class="separator" aria-hidden="true"><span>ou</span></div>
      <BaseButton variant="secondary" :loading="loading" @click="loginWithDemo">
        Essayer en mode démo
      </BaseButton>
    </section>
  </main>
</template>

<style scoped>
.auth-page {
  display: grid;
  min-height: 100dvh;
  place-items: center;
  padding: 24px;
  background: var(--bg-muted);
}

.auth-card {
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
  font-size: 1.8rem;
}

.intro {
  color: var(--fg-muted);
}

.notice,
.error {
  font-size: 0.9rem;
}

.error {
  color: var(--danger);
}

.google-button {
  display: flex;
  min-height: 42px;
  align-items: center;
  justify-content: center;
  padding: 8px 14px;
  border-radius: var(--radius);
  background: var(--accent);
  color: var(--accent-fg);
  font-weight: 600;
  text-decoration: none;
}

.google-button:hover {
  filter: brightness(0.94);
}

.separator {
  display: flex;
  align-items: center;
  gap: 12px;
  color: var(--fg-muted);
  font-size: 0.85rem;
}

.separator::before,
.separator::after {
  height: 1px;
  flex: 1;
  background: var(--border-color, #c8c8c8);
  content: '';
}

@media (max-width: 480px) {
  .auth-card {
    padding: 28px 22px;
  }
}
</style>
