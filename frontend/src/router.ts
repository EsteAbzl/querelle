import { createRouter, createWebHistory } from 'vue-router'
import HomeView from './views/HomeView.vue'
import InviteView from './views/InviteView.vue'
import LoginView from './views/LoginView.vue'
import NotFound from './views/NotFound.vue'
import UsernameView from './views/UsernameView.vue'
import { useSessionStore } from './stores/session'

const PENDING_INVITE_KEY = 'querelle-pending-invite'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'home', component: HomeView },
    { path: '/login', name: 'login', component: LoginView },
    { path: '/invite/:code', name: 'invite', component: InviteView },
    {
      path: '/welcome',
      alias: '/onboarding/username',
      name: 'username',
      component: UsernameView,
    },
    { path: '/:pathMatch(.*)*', name: 'not-found', component: NotFound },
  ],
})

router.beforeEach(async (to) => {
  const session = useSessionStore()
  await session.restore()

  if (
    to.name === 'invite' &&
    (session.status !== 'authenticated' || !session.me?.username)
  ) {
    sessionStorage.setItem(PENDING_INVITE_KEY, to.fullPath)
  }

  const pendingInvite = sessionStorage.getItem(PENDING_INVITE_KEY)
  if (
    session.status === 'authenticated' &&
    session.me?.username &&
    pendingInvite &&
    to.name !== 'invite'
  ) {
    sessionStorage.removeItem(PENDING_INVITE_KEY)
    if (pendingInvite.startsWith('/invite/')) return pendingInvite
  }

  if (session.status !== 'authenticated') {
    const error = session.restoreError ? 'restore' : to.query.error
    if (to.name === 'login') {
      return error && to.query.error !== error
        ? { name: 'login', query: { ...to.query, error } }
        : true
    }
    return { name: 'login', query: error ? { error } : undefined }
  }

  if (to.name === 'login') {
    return { name: session.me?.username ? 'home' : 'username' }
  }

  if (!session.me?.username && to.name !== 'username') {
    return { name: 'username' }
  }

  if (session.me?.username && to.name === 'username' && to.query.edit !== '1') {
    return { name: 'home' }
  }

  return true
})

export { router }
