<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ApiError } from '../api/client'
import { errorMessage } from '../api/errors'
import BaseButton from '../components/base/BaseButton.vue'
import BaseInput from '../components/base/BaseInput.vue'
import { useSessionStore } from '../stores/session'

const session = useSessionStore()
const route = useRoute()
const router = useRouter()
const username = ref(session.me?.username ?? '')
const fieldError = ref<string | undefined>()
const submitError = ref<string | null>(null)
const saving = ref(false)
const isEditing = computed(() => route.query.edit === '1')

function validateUsername(value: string): string | undefined {
  if (!/^[A-Za-z0-9_-]{3,32}$/.test(value)) {
    return 'Le pseudo doit contenir 3 à 32 caractères : lettres, chiffres, _ ou -.'
  }
  return undefined
}

async function saveUsername(): Promise<void> {
  fieldError.value = validateUsername(username.value)
  submitError.value = null
  if (fieldError.value) return

  saving.value = true
  try {
    await session.setUsername(username.value)
    await router.replace({ name: 'home' })
  } catch (error) {
    if (error instanceof ApiError && error.status === 409) {
      fieldError.value = 'Ce pseudo est déjà pris.'
    } else if (error instanceof ApiError && error.status === 422) {
      fieldError.value = 'Le pseudo doit contenir 3 à 32 caractères : lettres, chiffres, _ ou -.'
    } else {
      submitError.value = errorMessage(error)
    }
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <main class="auth-page">
    <section class="auth-card" aria-labelledby="username-title">
      <p class="brand">Querelle</p>
      <h1 id="username-title">{{ isEditing ? 'Modifier votre pseudo' : 'Choisissez un pseudo' }}</h1>
      <p class="intro">
        {{
          isEditing
            ? 'Votre pseudo est visible par les autres membres.'
            : 'Vous pourrez le modifier plus tard.'
        }}
      </p>
      <form class="username-form" @submit.prevent="saveUsername">
        <BaseInput
          v-model="username"
          label="Pseudo"
          hint="3 à 32 caractères : lettres, chiffres, _ ou -."
          :error="fieldError"
          autocomplete="nickname"
          minlength="3"
          maxlength="32"
          pattern="[A-Za-z0-9_-]{3,32}"
          required
          autofocus
          @update:model-value="fieldError = undefined"
        />
        <p v-if="submitError" class="error" role="alert">{{ submitError }}</p>
        <BaseButton type="submit" variant="primary" :loading="saving">Continuer</BaseButton>
      </form>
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
  width: min(100%, 460px);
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

.username-form {
  display: flex;
  flex-direction: column;
  gap: 16px;
  margin-top: 8px;
}

.error {
  color: var(--danger);
}

@media (max-width: 480px) {
  .auth-card {
    padding: 28px 22px;
  }
}
</style>
