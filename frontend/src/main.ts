import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import { router } from './router'
import { onSessionExpired } from './api/client'
import { useSessionStore } from './stores/session'
import { getThemePreference, setThemePreference } from './theme'
import './assets/main.css'

const pinia = createPinia()
const app = createApp(App)

app.use(pinia)
setThemePreference(getThemePreference())
onSessionExpired(() => {
  const session = useSessionStore(pinia)
  session.expire()
  void router.replace({ name: 'login', query: { expired: '1' } })
})
app.use(router).mount('#app')
