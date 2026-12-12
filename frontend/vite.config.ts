import vue from '@vitejs/plugin-vue'
import { defineConfig, loadEnv } from 'vite'

// The app calls the API with relative URLs (ADR-0011). In production, Traefik
// serves the front and the API on the same origin (ADR-0009). In development,
// the Vite server plays that role and forwards each path to its service.
// Defaults are the service ports from arc42 §7; override them in frontend/.env.
export default defineConfig(({ mode }) => {
  // No VITE_ prefix: these values stay in the dev server and never reach the bundle.
  const env = loadEnv(mode, process.cwd(), 'DEV_')
  const authUrl = env.DEV_AUTH_URL ?? 'http://localhost:8001'
  const chatUrl = env.DEV_CHAT_URL ?? 'http://localhost:8002'
  const realtimeUrl = env.DEV_REALTIME_URL ?? 'http://localhost:8004'

  return {
    devtools: {
      apply: 'serve',
    },
    plugins: [vue()],
    server: {
      // First match wins: /api/auth before the other /api routes.
      proxy: {
        '/api/auth': { target: authUrl, secure: false },
        '/api': { target: chatUrl, secure: false },
        '/ws': { target: realtimeUrl, ws: true, secure: false },
      },
    },
  }
})
