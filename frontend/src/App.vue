<template>
  <div class="app-shell">
    <!-- Custom Titlebar -->
    <div class="titlebar">
      <div class="flex items-center gap-2" style="flex:1">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none">
          <path d="M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5" stroke="#388bfd" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
        <span style="font-weight:700;font-size:14px;letter-spacing:0.5px">VulnMate</span>
        <span style="color:var(--text-muted);font-size:11px">AI Pentesting Platform</span>
      </div>

      <!-- Connection status -->
      <div class="flex items-center gap-2 no-drag" style="font-size:12px;color:var(--text-secondary)">
        <span class="dot" :class="wsStatus === 'connected' ? 'active' : 'error'"></span>
        {{ wsStatus === 'connected' ? 'Backend Connected' : 'Disconnected' }}
      </div>

      <!-- Window controls (Windows style) -->
      <div class="flex no-drag" style="margin-left:16px;gap:0">
        <button class="win-btn" @click="$api?.minimize()">─</button>
        <button class="win-btn" @click="$api?.maximize()">▭</button>
        <button class="win-btn close" @click="$api?.close()">✕</button>
      </div>
    </div>

    <!-- Main layout -->
    <div class="main-layout">
      <!-- Sidebar Navigation -->
      <nav class="sidebar">
        <div style="padding:12px 8px">
          <router-link
            v-for="item in navItems"
            :key="item.path"
            :to="item.path"
            class="nav-item"
            :class="{ active: $route.path === item.path }"
          >
            <span class="nav-icon">{{ item.icon }}</span>
            <span>{{ item.label }}</span>
            <span v-if="item.badge" class="nav-badge">{{ item.badge }}</span>
          </router-link>
        </div>

        <!-- Bottom status -->
        <div style="margin-top:auto;padding:12px;border-top:1px solid var(--border)">
          <div class="text-xs text-muted" style="display:flex;justify-content:space-between;margin-bottom:4px">
            <span>Proxy</span>
            <span :style="{color: proxyStore.running ? 'var(--accent-green)' : 'var(--text-muted)'}">
              {{ proxyStore.running ? `:${proxyStore.port}` : 'Off' }}
            </span>
          </div>
          <div class="text-xs text-muted" style="display:flex;justify-content:space-between">
            <span>Agents</span>
            <span style="color:var(--accent-blue)">{{ activeAgents }}/{{ agentsStore.agents.length }}</span>
          </div>
        </div>
      </nav>

      <!-- Page content -->
      <main class="content-area">
        <router-view v-slot="{ Component }">
          <transition name="fade" mode="out-in">
            <component :is="Component" />
          </transition>
        </router-view>
      </main>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { useAgentsStore, useProxyStore } from './stores'
import ws from './services/websocket'

const $route = useRoute()
const agentsStore = useAgentsStore()
const proxyStore = useProxyStore()

const wsStatus = ref('disconnected')
const $api = window.api  // Electron preload bridge

const navItems = [
  { path: '/',          icon: '⬛', label: 'Dashboard' },
  { path: '/terminal',  icon: '⌨️', label: 'Terminal' },
  { path: '/proxy',     icon: '🔀', label: 'Proxy / Intercept' },
  { path: '/repeater',  icon: '🔁', label: 'Repeater' },
  { path: '/agents',    icon: '🤖', label: 'AI Agents' },
  { path: '/findings',  icon: '🎯', label: 'Findings' },
]

const activeAgents = computed(() =>
  agentsStore.agents.filter(a => a.status === 'running').length
)

onMounted(() => {
  ws.connect(`vulnmate-${Date.now()}`)
  ws.on('connection_change', (status) => { wsStatus.value = status })
  agentsStore.fetchStatus()
  agentsStore.fetchFindings()

  // Refresh agent status every 10s
  setInterval(() => agentsStore.fetchStatus(), 10000)
})
</script>

<style>
.nav-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 12px;
  border-radius: var(--radius-sm);
  color: var(--text-secondary);
  text-decoration: none;
  font-size: 13px;
  font-weight: 500;
  margin-bottom: 2px;
  transition: all 0.1s;
  cursor: pointer;
}
.nav-item:hover { background: var(--bg-elevated); color: var(--text-primary); }
.nav-item.active { background: rgba(56,139,253,0.12); color: var(--accent-blue); border-left: 2px solid var(--accent-blue); }
.nav-icon { font-size: 16px; width: 20px; text-align: center; }
.nav-badge {
  margin-left: auto;
  background: var(--accent-red);
  color: #fff;
  font-size: 10px;
  padding: 1px 5px;
  border-radius: 8px;
  font-weight: 700;
}

.win-btn {
  background: none; border: none;
  color: var(--text-secondary);
  padding: 0 12px; height: var(--titlebar-h);
  cursor: pointer; font-size: 12px;
  transition: background 0.1s;
}
.win-btn:hover { background: var(--bg-overlay); color: var(--text-primary); }
.win-btn.close:hover { background: var(--accent-red); color: #fff; }
</style>
