<template>
  <div style="padding:24px;overflow:auto;height:100%">
    <h2 style="margin-bottom:20px">⬛ Dashboard</h2>

    <!-- Stats Row -->
    <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:16px;margin-bottom:24px">
      <div class="card stat-card" v-for="stat in stats" :key="stat.label">
        <div class="stat-value" :style="{color: stat.color}">{{ stat.value }}</div>
        <div class="stat-label">{{ stat.label }}</div>
      </div>
    </div>

    <!-- Middle row: Agent panels + Quick Actions -->
    <div style="display:grid;grid-template-columns:2fr 1fr;gap:16px;margin-bottom:24px">
      <!-- AI Agents Overview -->
      <div class="card">
        <div class="card-header">
          <span>🤖 AI Agents</span>
          <button class="btn btn-ghost text-xs" @click="refreshStatus">↻ Refresh</button>
        </div>
        <div style="padding:12px;display:grid;grid-template-columns:repeat(3,1fr);gap:10px">
          <div v-for="agent in agentsStore.agents" :key="agent.name"
               class="agent-mini-card" :class="agent.status">
            <div class="flex items-center gap-2">
              <span class="dot" :class="agent.status"></span>
              <span style="font-size:12px;font-weight:600">{{ agent.name }}</span>
            </div>
            <div class="text-xs text-muted" style="margin-top:4px">
              {{ agent.task_count }} tasks · {{ agent.success_rate }}% OK
            </div>
          </div>
          <div v-if="!agentsStore.agents.length" style="color:var(--text-muted);font-size:12px;grid-column:span 3;padding:8px">
            No agents loaded yet. Backend must be running.
          </div>
        </div>
      </div>

      <!-- Quick actions -->
      <div class="card">
        <div class="card-header"><span>⚡ Quick Start</span></div>
        <div style="padding:12px;display:flex;flex-direction:column;gap:8px">
          <button class="btn btn-primary w-full" @click="$router.push('/terminal')">🖥 Open Terminal</button>
          <button class="btn btn-ghost w-full" @click="$router.push('/proxy')">🔀 Start Proxy</button>
          <button class="btn btn-ghost w-full" @click="$router.push('/agents')">🤖 Run Analysis</button>
          <button class="btn btn-ghost w-full" @click="$router.push('/repeater')">🔁 Repeater</button>
        </div>
      </div>
    </div>

    <!-- Proxy Log + Recent Findings -->
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:16px">
      <div class="card">
        <div class="card-header"><span>📡 Proxy Traffic Log</span>
          <span class="text-xs text-muted">{{ proxyStore.proxyLog.length }} entries</span>
        </div>
        <div style="height:200px;overflow-y:auto;padding:8px;">
          <div v-for="(entry, i) in proxyStore.proxyLog.slice(0,50)" :key="i"
               class="log-entry-row">
            <span class="text-xs text-muted">{{ entry.timestamp?.slice(11,19) }}</span>
            <span class="text-xs" :class="`method-${(entry.method||'').toLowerCase()}`">
              {{ entry.method || entry.type }}
            </span>
            <span class="text-xs truncate" style="flex:1">{{ entry.url || entry.status_code }}</span>
          </div>
          <div v-if="!proxyStore.proxyLog.length" class="text-xs text-muted" style="padding:8px">
            No traffic yet. Start the proxy and browse to see traffic here.
          </div>
        </div>
      </div>

      <div class="card">
        <div class="card-header"><span>🎯 Recent Findings</span>
          <span class="text-xs text-muted">{{ agentsStore.findings.length }} total</span>
        </div>
        <div style="height:200px;overflow-y:auto;padding:8px;">
          <div v-for="f in agentsStore.findings.slice(-10).reverse()" :key="f.agent + f.timestamp"
               class="log-entry-row">
            <span class="text-xs text-muted">{{ f.agent }}</span>
            <span class="text-xs truncate" style="flex:1;color:var(--text-primary)">
              {{ typeof f.finding === 'string' ? f.finding : JSON.stringify(f.finding).slice(0,80) }}
            </span>
          </div>
          <div v-if="!agentsStore.findings.length" class="text-xs text-muted" style="padding:8px">
            No findings yet. Run an analysis to see results here.
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { useAgentsStore, useProxyStore } from '../stores'

const $router = useRouter()
const agentsStore = useAgentsStore()
const proxyStore = useProxyStore()

const stats = computed(() => [
  { label: 'Active Agents', value: agentsStore.agents.filter(a => a.status === 'running').length, color: 'var(--accent-green)' },
  { label: 'Proxy Traffic', value: proxyStore.proxyLog.length, color: 'var(--accent-blue)' },
  { label: 'Intercepted', value: proxyStore.requestQueue.length, color: 'var(--accent-orange)' },
  { label: 'Findings', value: agentsStore.findings.length, color: 'var(--accent-red)' },
])

function refreshStatus() { agentsStore.fetchStatus() }
</script>

<style scoped>
.stat-card { padding:16px;text-align:center; }
.stat-value { font-size:32px;font-weight:700;margin-bottom:4px;font-variant-numeric:tabular-nums; }
.stat-label { font-size:12px;color:var(--text-secondary); }
.agent-mini-card {
  padding:8px 10px;
  border-radius:var(--radius-sm);
  border:1px solid var(--border);
  background:var(--bg-overlay);
}
.agent-mini-card.running { border-color:rgba(63,185,80,0.4); background:rgba(63,185,80,0.05); }
.agent-mini-card.error   { border-color:rgba(248,81,73,0.4); }
.log-entry-row {
  display:flex;align-items:center;gap:8px;
  padding:3px 4px;border-radius:3px;
}
.log-entry-row:hover { background:var(--bg-elevated); }
</style>
