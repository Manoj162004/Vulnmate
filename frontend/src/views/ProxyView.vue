<template>
  <div style="display:flex;flex-direction:column;height:100%;overflow:hidden">
    <!-- Toolbar -->
    <div style="padding:8px 16px;background:var(--bg-surface);border-bottom:1px solid var(--border);display:flex;align-items:center;gap:10px;flex-shrink:0">
      <h3 style="margin:0">🔀 Proxy</h3>
      <div class="flex items-center gap-2" style="margin-left:auto">
        <input v-model.number="port" type="number" style="width:80px" placeholder="8080">
        <button class="btn btn-success" v-if="!running" @click="startProxy">▶ Start</button>
        <button class="btn btn-danger" v-else @click="stopProxy">■ Stop</button>
        <div class="flex items-center gap-2" style="margin-left:8px">
          <label style="font-size:12px">Intercept</label>
          <div class="toggle-switch" :class="{on: interceptorEnabled}" @click="toggleInterceptor">
            <div class="toggle-thumb"></div>
          </div>
        </div>
      </div>
    </div>

    <!-- Setup Guide (when proxy not running) -->
    <div v-if="!running" style="padding:24px;color:var(--text-secondary);max-width:600px">
      <h3 style="margin-bottom:12px">Configure Your Browser</h3>
      <ol style="line-height:2;font-size:13px;padding-left:20px">
        <li>Click <strong style="color:var(--accent-green)">▶ Start</strong> to start the MITM proxy on port {{ port }}</li>
        <li>Configure your browser to use HTTP proxy: <code>127.0.0.1:{{ port }}</code></li>
        <li>Install the VulnMate CA certificate (download from <code>http://mitm.it</code>)</li>
        <li>Enable <strong>Intercept</strong> to hold requests for inspection</li>
      </ol>
    </div>

    <!-- Main Panel (when running) -->
    <div v-else style="flex:1;display:grid;grid-template-columns:1fr 1fr;overflow:hidden">
      <!-- Traffic Log -->
      <div style="border-right:1px solid var(--border);overflow:hidden;display:flex;flex-direction:column">
        <div style="padding:8px 12px;border-bottom:1px solid var(--border);font-size:12px;color:var(--text-secondary);display:flex;justify-content:space-between">
          <span>HTTP History ({{ proxyStore.proxyLog.length }})</span>
          <span style="color:var(--accent-green)">● Live</span>
        </div>
        <div style="flex:1;overflow-y:auto">
          <div v-for="(entry, i) in proxyStore.proxyLog" :key="i"
               class="request-row"
               :class="{selected: selectedEntry === i}"
               @click="selectEntry(i, entry)">
            <span class="text-xs" :class="`method-${(entry.method||'GET').toLowerCase()}`" style="width:50px;flex-shrink:0;font-weight:600">
              {{ entry.method || '-' }}
            </span>
            <span class="text-xs" style="width:40px;flex-shrink:0;color:var(--text-muted)">
              {{ entry.status_code || '' }}
            </span>
            <span class="text-xs truncate" style="flex:1">{{ entry.url || entry.host }}</span>
          </div>
          <div v-if="!proxyStore.proxyLog.length" style="padding:16px;color:var(--text-muted);font-size:12px">
            Waiting for traffic… Browse through the proxy to see requests here.
          </div>
        </div>
      </div>

      <!-- Request Detail / Interceptor queue -->
      <div style="display:flex;flex-direction:column;overflow:hidden">
        <!-- Interceptor Queue Tab -->
        <div style="padding:8px 12px;border-bottom:1px solid var(--border);display:flex;gap:8px;font-size:12px;background:var(--bg-surface)">
          <button class="btn btn-ghost" style="font-size:11px" :class="{active: tab==='detail'}" @click="tab='detail'">
            Request Detail
          </button>
          <button class="btn btn-ghost" style="font-size:11px" :class="{active: tab==='intercept'}" @click="tab='intercept'">
            Intercepted ({{ proxyStore.requestQueue.length }})
          </button>
        </div>

        <!-- Detail Tab -->
        <div v-if="tab==='detail'" style="flex:1;overflow-y:auto;padding:12px;font-family:var(--font-mono);font-size:12px">
          <div v-if="detailEntry">
            <div style="margin-bottom:8px;color:var(--accent-blue)">{{ detailEntry.method }} {{ detailEntry.url }}</div>
            <div style="color:var(--text-secondary);margin-bottom:4px">Headers:</div>
            <pre style="color:var(--text-primary);font-size:11px">{{ JSON.stringify(detailEntry.headers, null, 2) }}</pre>
            <div v-if="detailEntry.body" style="margin-top:8px">
              <div style="color:var(--text-secondary);margin-bottom:4px">Body:</div>
              <pre>{{ detailEntry.body }}</pre>
            </div>
            <div style="margin-top:12px;display:flex;gap:8px">
              <button class="btn btn-primary" style="font-size:12px" @click="sendToRepeater">Send to Repeater</button>
              <button class="btn btn-ghost" style="font-size:12px" @click="analyzeRequest">🤖 AI Analyze</button>
            </div>
          </div>
          <div v-else style="color:var(--text-muted)">Click a request to inspect it.</div>
        </div>

        <!-- Intercept Tab -->
        <div v-else style="flex:1;overflow-y:auto;padding:8px">
          <div v-for="req in proxyStore.requestQueue" :key="req.id" class="intercept-card">
            <div class="flex items-center justify-between" style="margin-bottom:8px">
              <div class="flex items-center gap-2">
                <span :class="`method-${req.method.toLowerCase()}`" style="font-weight:700">{{ req.method }}</span>
                <span class="text-xs truncate" style="max-width:200px">{{ req.url }}</span>
              </div>
              <div class="flex gap-2">
                <button class="btn btn-success" style="font-size:11px" @click="forwardReq(req.id)">Forward</button>
                <button class="btn btn-danger" style="font-size:11px" @click="dropReq(req.id)">Drop</button>
              </div>
            </div>
          </div>
          <div v-if="!proxyStore.requestQueue.length" style="color:var(--text-muted);font-size:12px;padding:8px">
            No intercepted requests. Enable the intercept toggle above.
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { useProxyStore } from '../stores'
import { proxyAPI } from '../services/api'
import { useRouter } from 'vue-router'

const router = useRouter()
const proxyStore = useProxyStore()
const port = ref(proxyStore.port || 8080)
const running = computed(() => proxyStore.running)
const interceptorEnabled = computed(() => proxyStore.interceptorEnabled)
const tab = ref('detail')
const selectedEntry = ref(null)
const detailEntry = ref(null)

async function startProxy() {
  await proxyAPI.start('127.0.0.1', port.value)
  proxyStore.running = true
  proxyStore.port = port.value
}
async function stopProxy() {
  await proxyAPI.stop()
  proxyStore.running = false
}
async function toggleInterceptor() {
  const newState = !proxyStore.interceptorEnabled
  await proxyAPI.toggleInterceptor(newState)
  proxyStore.interceptorEnabled = newState
}

function selectEntry(i, entry) { selectedEntry.value = i; detailEntry.value = entry }
function sendToRepeater() {
  if (detailEntry.value) {
    proxyStore.setRepeaterRequest(detailEntry.value)
    router.push('/repeater')
  }
}

async function forwardReq(id) { await proxyAPI.forwardRequest(id) }
async function dropReq(id) { await proxyAPI.dropRequest(id) }

async function analyzeRequest() {
  if (!detailEntry.value) return
  const { data } = await import('../services/api').then(m => m.agentsAPI.analyzeTraffic(detailEntry.value))
  alert(data?.request_analysis?.analysis || 'Analysis complete. Check Agents view.')
}
</script>

<style scoped>
.request-row {
  display:flex;align-items:center;gap:8px;padding:5px 12px;cursor:pointer;
  border-bottom:1px solid var(--border);
}
.request-row:hover,.request-row.selected { background:var(--bg-elevated); }
.intercept-card {
  background:var(--bg-surface);border:1px solid var(--border);
  border-radius:var(--radius-sm);padding:10px 12px;margin-bottom:8px;
}
.toggle-switch {
  width:36px;height:20px;background:var(--border);border-radius:10px;
  cursor:pointer;position:relative;transition:background 0.2s;
}
.toggle-switch.on { background:var(--accent-green); }
.toggle-thumb {
  position:absolute;top:3px;left:3px;width:14px;height:14px;
  background:#fff;border-radius:50%;transition:left 0.15s;
}
.toggle-switch.on .toggle-thumb { left:19px; }
.btn.active { background:var(--bg-elevated);color:var(--text-primary); }
</style>
