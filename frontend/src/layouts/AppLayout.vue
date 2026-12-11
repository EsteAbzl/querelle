<template>
  <div class="layout">
    <header class="header"><slot name="header" /></header>
    <nav class="sidebar"><slot name="sidebar" /></nav>
    <main class="main"><slot name="main" /></main>
    <aside class="aside"><slot name="aside" /></aside>
  </div>
</template>

<style scoped>
.layout {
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
  border-bottom: var(--border);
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
</style>
