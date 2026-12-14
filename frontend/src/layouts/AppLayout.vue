<script setup lang="ts">
import { useTemplateRef } from 'vue'

// Wide screens: three columns. Below 1280 px the member list becomes a drawer,
// below 768 px the sidebar too, so that only the messages stay on screen.
//
// The drawers are popovers: the browser opens them from their button, closes
// them on Escape or on a click outside, and gives the focus back to the button.
// Above their breakpoint, the CSS shows them as plain grid columns.

const sidebar = useTemplateRef<HTMLElement>('sidebar')
const aside = useTemplateRef<HTMLElement>('aside')

/** Closes the open drawer, if any (a channel was chosen: show the messages). */
function closeDrawers(): void {
  for (const panel of [sidebar.value, aside.value]) {
    if (panel?.matches(':popover-open')) panel.hidePopover()
  }
}

defineExpose({ closeDrawers })
</script>

<template>
  <div class="layout">
    <header class="header">
      <button
        class="toggle sidebar-toggle"
        type="button"
        popovertarget="layout-sidebar"
        aria-label="Serveurs et channels"
        title="Serveurs et channels"
      >
        <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true">
          <path d="M4 6h16M4 12h16M4 18h16" stroke="currentColor" stroke-width="2" />
        </svg>
      </button>
      <div class="header-content"><slot name="header" /></div>
      <button
        class="toggle aside-toggle"
        type="button"
        popovertarget="layout-aside"
        aria-label="Membres"
        title="Membres"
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
    <nav id="layout-sidebar" ref="sidebar" class="sidebar" popover aria-label="Serveurs et channels">
      <slot name="sidebar" />
    </nav>
    <main class="main">
      <slot name="main" />
    </main>
    <aside id="layout-aside" ref="aside" class="aside" popover aria-label="Membres">
      <slot name="aside" />
    </aside>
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

.main {
  grid-area: main;
  min-width: 0;
  min-height: 0;
}

/* Grid columns: undo the browser's popover style (hidden, fixed, centred). */
.sidebar,
.aside {
  display: block;
  position: static;
  inset: auto;
  width: auto;
  height: auto;
  min-height: 0;
  margin: 0;
  padding: 0;
  border: 0;
  overflow-y: auto;
  color: inherit;
  background: var(--bg-muted);
}

.sidebar {
  grid-area: sidebar;
  border-right: var(--border);
}

.aside {
  grid-area: aside;
  border-left: var(--border);
}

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
.layout:has(.sidebar:popover-open) .sidebar-toggle,
.layout:has(.aside:popover-open) .aside-toggle {
  background: var(--bg-hover);
  color: var(--fg);
}

/* An open popover lives in the top layer. Opened as a drawer, then the screen
   widened: lay it over its column until it closes. */
@media (min-width: 768px) {
  .sidebar:popover-open {
    position: fixed;
    inset: var(--header-h) auto 0 0;
    width: var(--sidebar-w);
  }
}

@media (min-width: 1280px) {
  .aside:popover-open {
    position: fixed;
    inset: var(--header-h) 0 0 auto;
    width: var(--aside-w);
  }
}

/* Drawers. Closed, they are display: none, so Tab and screen readers skip them;
   allow-discrete delays that until the slide is over. */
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
    display: none;
    position: fixed;
    inset: 0 0 0 auto;
    width: var(--drawer-w);
    box-shadow: -8px 0 24px rgb(0 0 0 / 0.15);
    transform: translateX(100%);
    transition:
      transform var(--drawer-speed) ease,
      display var(--drawer-speed) allow-discrete,
      overlay var(--drawer-speed) allow-discrete;
  }

  .aside:popover-open {
    display: block;
    transform: none;
  }

  @starting-style {
    .aside:popover-open {
      transform: translateX(100%);
    }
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
    display: none;
    position: fixed;
    inset: 0 auto 0 0;
    width: var(--drawer-w);
    box-shadow: 8px 0 24px rgb(0 0 0 / 0.15);
    transform: translateX(-100%);
    transition:
      transform var(--drawer-speed) ease,
      display var(--drawer-speed) allow-discrete,
      overlay var(--drawer-speed) allow-discrete;
  }

  .sidebar:popover-open {
    display: block;
    transform: none;
  }

  @starting-style {
    .sidebar:popover-open {
      transform: translateX(-100%);
    }
  }
}

@media (max-width: 1279.98px) {
  .aside::backdrop,
  .sidebar::backdrop {
    background: rgb(0 0 0 / 0.4);
  }
}

@media (prefers-reduced-motion: reduce) {
  .layout {
    --drawer-speed: 0s;
  }
}
</style>
