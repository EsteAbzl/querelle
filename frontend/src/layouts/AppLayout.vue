<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, useTemplateRef, watch } from 'vue'
import { useMediaQuery } from '../composables/useMediaQuery'

// Wide screens: three columns. Below 1280 px the member list becomes a drawer,
// below 768 px the sidebar too, so that only the messages stay on screen.
// Keep in sync with the media queries of the <style> block.
const tablet = useMediaQuery('(max-width: 1279.98px)')
const mobile = useMediaQuery('(max-width: 767.98px)')

type Drawer = 'sidebar' | 'aside'

const openDrawer = ref<Drawer | null>(null)
const drawerOpen = computed(() => openDrawer.value !== null)

const sidebar = useTemplateRef<HTMLElement>('sidebar')
const aside = useTemplateRef<HTMLElement>('aside')
const sidebarToggle = useTemplateRef<HTMLButtonElement>('sidebarToggle')
const asideToggle = useTemplateRef<HTMLButtonElement>('asideToggle')

const FOCUSABLE = 'button:not([disabled]), [href], input, select, textarea, [tabindex]:not([tabindex="-1"])'

async function toggle(drawer: Drawer): Promise<void> {
  if (openDrawer.value === drawer) {
    void closeDrawers()
    return
  }
  openDrawer.value = drawer
  await nextTick()
  const panel = drawer === 'sidebar' ? sidebar.value : aside.value
  panel?.querySelector<HTMLElement>(FOCUSABLE)?.focus()
}

async function closeDrawers(): Promise<void> {
  const drawer = openDrawer.value
  if (!drawer) return
  const panel = drawer === 'sidebar' ? sidebar.value : aside.value
  const active = document.activeElement
  const focusInDrawer = !active || active === document.body || !!panel?.contains(active)
  openDrawer.value = null
  if (!focusInDrawer) return
  // The drawer is being hidden: give the focus back to its button, once the
  // header is no longer inert.
  await nextTick()
  ;(drawer === 'sidebar' ? sidebarToggle.value : asideToggle.value)?.focus()
}

function onKeydown(event: KeyboardEvent): void {
  // Escape in a modal closes the modal only.
  if (event.key !== 'Escape' || !drawerOpen.value) return
  if (event.target instanceof Element && event.target.closest('dialog')) return
  void closeDrawers()
}

// On the document: after a modal closes, the focus may be back on <body>.
onMounted(() => document.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => document.removeEventListener('keydown', onKeydown))

// A drawer left open would stay over the page once its panel is a column again.
watch([tablet, mobile], () => void closeDrawers())

defineExpose({ closeDrawers })
</script>

<template>
  <div
    class="layout"
    :class="{ 'sidebar-open': openDrawer === 'sidebar', 'aside-open': openDrawer === 'aside' }"
  >
    <header class="header" :inert="drawerOpen">
      <button
        ref="sidebarToggle"
        class="toggle sidebar-toggle"
        type="button"
        aria-controls="layout-sidebar"
        :aria-expanded="openDrawer === 'sidebar'"
        aria-label="Serveurs et channels"
        title="Serveurs et channels"
        @click="toggle('sidebar')"
      >
        <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true">
          <path d="M4 6h16M4 12h16M4 18h16" stroke="currentColor" stroke-width="2" />
        </svg>
      </button>
      <div class="header-content"><slot name="header" /></div>
      <button
        ref="asideToggle"
        class="toggle aside-toggle"
        type="button"
        aria-controls="layout-aside"
        :aria-expanded="openDrawer === 'aside'"
        aria-label="Membres"
        title="Membres"
        @click="toggle('aside')"
      >
        <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true">
          <g fill="none" stroke="currentColor" stroke-width="1.8">
            <circle cx="9" cy="8" r="3.5" />
            <path d="M2.5 20c0-3.6 2.9-6 6.5-6s6.5 2.4 6.5 6" />
            <path d="M16 4.8a3.5 3.5 0 0 1 0 6.4M18 14.4c2.1.8 3.5 2.8 3.5 5.6" />
          </g>
        </svg>
      </button>
    </header>
    <nav
      id="layout-sidebar"
      ref="sidebar"
      class="sidebar"
      aria-label="Serveurs et channels"
      :inert="openDrawer === 'aside'"
    >
      <slot name="sidebar" />
    </nav>
    <main class="main" :inert="drawerOpen">
      <slot name="main" />
    </main>
    <aside
      id="layout-aside"
      ref="aside"
      class="aside"
      aria-label="Membres"
      :inert="openDrawer === 'sidebar'"
    >
      <slot name="aside" />
    </aside>
    <div v-if="drawerOpen" class="backdrop" aria-hidden="true" @click="closeDrawers" />
  </div>
</template>

<style scoped>
.layout {
  --drawer-w: min(85vw, 300px);
  --drawer-speed: 0.2s;

  display: grid;
  grid-template-columns: var(--sidebar-w) 1fr var(--aside-w);
  grid-template-rows: var(--header-h) 1fr;
  grid-template-areas:
    'header  header header'
    'sidebar main   aside';
  height: 100dvh;
  overflow: hidden;
}

.header {
  grid-area: header;
  display: flex;
  align-items: center;
  min-width: 0;
  border-bottom: var(--border);
}

.header-content {
  min-width: 0;
  height: 100%;
  flex: 1;
}

.sidebar {
  grid-area: sidebar;
  border-right: var(--border);
  background: var(--bg-muted);
  min-height: 0;
  overflow-y: auto;
}

.main {
  grid-area: main;
  min-width: 0;
  min-height: 0;
}

.aside {
  grid-area: aside;
  border-left: var(--border);
  background: var(--bg-muted);
  min-height: 0;
  overflow-y: auto;
}

/* Below the breakpoints, the panels slide in as drawers. A closed one is also
   hidden, so that Tab and screen readers skip it: visibility switches after the
   slide when closing, at once when opening. */

/* Shown only below the breakpoint where its panel becomes a drawer. */
.toggle {
  display: none;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  width: 44px;
  height: 44px;
  margin: 0 4px;
  border-radius: var(--radius);
  color: var(--fg-muted);
}

.toggle:hover,
.toggle[aria-expanded='true'] {
  background: var(--bg-hover);
  color: var(--fg);
}

.backdrop {
  position: fixed;
  z-index: 10;
  inset: 0;
  background: rgb(0 0 0 / 0.4);
}

@media (max-width: 1279.98px) {
  .layout {
    grid-template-columns: var(--sidebar-w) 1fr;
    grid-template-areas:
      'header  header'
      'sidebar main';
  }

  .aside-toggle {
    display: flex;
  }

  .aside {
    position: fixed;
    z-index: 11;
    inset: 0 0 0 auto;
    width: var(--drawer-w);
    box-shadow: -8px 0 24px rgb(0 0 0 / 0.15);
    transform: translateX(100%);
    visibility: hidden;
    transition:
      transform var(--drawer-speed) ease,
      visibility 0s linear var(--drawer-speed);
  }

  .aside-open .aside {
    transform: none;
    visibility: visible;
    transition: transform var(--drawer-speed) ease;
  }
}

@media (max-width: 767.98px) {
  .layout {
    grid-template-columns: 1fr;
    grid-template-areas:
      'header'
      'main';
  }

  .sidebar-toggle {
    display: flex;
  }

  .sidebar {
    position: fixed;
    z-index: 11;
    inset: 0 auto 0 0;
    width: var(--drawer-w);
    box-shadow: 8px 0 24px rgb(0 0 0 / 0.15);
    transform: translateX(-100%);
    visibility: hidden;
    transition:
      transform var(--drawer-speed) ease,
      visibility 0s linear var(--drawer-speed);
  }

  .sidebar-open .sidebar {
    transform: none;
    visibility: visible;
    transition: transform var(--drawer-speed) ease;
  }
}

@media (prefers-reduced-motion: reduce) {
  .layout {
    --drawer-speed: 0s;
  }
}
</style>
