<template>
  <div style="display:flex;height:100%;overflow:hidden">
    <!-- Left: Request builder -->
    <div style="width:50%;border-right:1px solid var(--border);display:flex;flex-direction:column">
      <div style="padding:8px 16px;background:var(--bg-surface);border-bottom:1px solid var(--border);flex-shrink:0">
        <h3 style="margin:0">🔁 Repeater</h3>
      </div>

      <div style="padding:12px;flex-shrink:0">
        <!-- Request line -->
        <div class="flex gap-2" style="margin-bottom:10px">
          <select v-model="method" style="width:90px">
            <option>GET</option><option>POST</option><option>PUT</option>
            <option>DELETE</option><option>PATCH</option><option>HEAD</option><option>OPTIONS</option>
          </select>
          <input v-model="url" placeholder="https://target.com/api/endpoint" style="flex:1">
          <button class="btn btn-primary" :disabled="sending" @click="sendRequest">
            {{ sending ? '…' : '▶ Send' }}
          </button>
        </div>

        <!-- Headers -->
        <div style="margin-bottom:8px">
          <div style="font-size:11px;color:var(--text-secondary);margin-bottom:4px;font-weight:600">HEADERS</div>
          <div v-for="(h, i) in headers" :key="i" class="flex gap-2" style="margin-bottom:4px">
            <input v-model="h.key" placeholder="Header-Name" style="flex:1;font-size:12px">
            <input v-model="h.value" placeholder="value" style="flex:1;font-size:12px">
            <button class="btn btn-ghost" style="padding:4px 8px" @click="removeHeader(i)">×</button>
          </div>
          <button class="btn btn-ghost" style="font-size:11px" @click="addHeader">+ Add Header</button>
        </div>

        <!-- Body -->
        <div>
          <div style="font-size:11px;color:var(--text-secondary);margin-bottom:4px;font-weight:600">BODY</div>
          <textarea v-model="body" rows="8" style="font-family:var(--font-mono);font-size:12px" placeholder='{"key":"value"}'></textarea>
        </div>
      </div>
    </div>

    <!-- Right: Response + History -->
    <div style="flex:1;display:flex;flex-direction:column">
      <!-- Response -->
      <div style="padding:8px 16px;background:var(--bg-surface);border-bottom:1px solid var(--border);display:flex;align-items:center;gap:8px">
        <span style="font-size:12px;font-weight:600">Response</span>
        <span v-if="response" class="badge" :class="statusClass(response.status_code)">
          {{ response.status_code }}
        </span>
        <span v-if="response" class="text-xs text-muted">{{ response.time_ms }}ms · {{ formatSize(response.size_bytes) }}</span>
        <div style="margin-left:auto;display:flex;gap:6px">
          <button class="btn btn-ghost" style="font-size:11px" @click="analyzeResponse">🤖 Analyze</button>
        </div>
      </div>

      <div style="flex:1;overflow:auto;padding:12px;font-family:var(--font-mono);font-size:12px">
        <div v-if="response">
          <div style="color:var(--text-secondary);margin-bottom:4px">Headers:</div>
          <pre style="font-size:11px;margin-bottom:8px;color:var(--accent-cyan)">{{ JSON.stringify(response.headers, null, 2) }}</pre>
          <div style="color:var(--text-secondary);margin-bottom:4px">Body:</div>
          <pre>{{ formattedBody }}</pre>
        </div>
        <div v-else-if="aiAnalysis" style="color:var(--accent-blue);white-space:pre-wrap">{{ aiAnalysis }}</div>
        <div v-else style="color:var(--text-muted)">Send a request to see the response here.</div>
      </div>

      <!-- History -->
      <div style="height:160px;border-top:1px solid var(--border);overflow:hidden;display:flex;flex-direction:column">
        <div style="padding:6px 12px;font-size:11px;color:var(--text-secondary);border-bottom:1px solid var(--border)">
          History ({{ history.length }})
        </div>
        <div style="flex:1;overflow-y:auto">
          <div v-for="(h, i) in history.slice().reverse()" :key="h.id"
               class="request-row" @click="loadFromHistory(h)">
            <span class="text-xs" :class="`method-${h.request.method.toLowerCase()}`" style="width:44px;font-weight:600">{{ h.request.method }}</span>
            <span class="badge text-xs" :class="statusClass(h.response.status_code)" style="width:36px">{{ h.response.status_code }}</span>
            <span class="text-xs truncate" style="flex:1">{{ h.request.url }}</span>
            <span class="text-xs text-muted">{{ h.response.time_ms }}ms</span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { repeaterAPI, agentsAPI } from '../services/api'
import { useProxyStore } from '../stores'

const proxyStore = useProxyStore()
const method = ref('GET')
const url = ref('')
const headers = ref([{ key: 'Content-Type', value: 'application/json' }])
const body = ref('')
const response = ref(null)
const sending = ref(false)
const history = ref([])
const aiAnalysis = ref('')

onMounted(() => {
  if (proxyStore.repeaterRequest) {
    const req = proxyStore.repeaterRequest
    method.value = req.method || 'GET'
    url.value = req.url || ''
    body.value = req.body || ''
    if (req.headers) {
      headers.value = Object.entries(req.headers).map(([key, value]) => ({ key, value }))
    }
    // Clear the store so it doesn't re-populate on manual navigation
    proxyStore.setRepeaterRequest(null)
  }
})

const formattedBody = computed(() => {
  if (!response.value?.body) return ''
  try { return JSON.stringify(JSON.parse(response.value.body), null, 2) }
  catch { return response.value.body }
})

async function sendRequest() {
  if (!url.value) return
  sending.value = true; aiAnalysis.value = ''
  const hdrs = Object.fromEntries(headers.value.filter(h => h.key).map(h => [h.key, h.value]))
  try {
    const { data } = await repeaterAPI.send(method.value, url.value, hdrs, body.value || null)
    response.value = data.response
    history.value.push(data)
  } catch (e) { response.value = { status_code: 0, body: e.message, headers: {}, time_ms: 0, size_bytes: 0 } }
  finally { sending.value = false }
}

async function analyzeResponse() {
  if (!response.value) return
  try {
    const { data } = await agentsAPI.analyzeTraffic(
      { method: method.value, url: url.value, headers: Object.fromEntries(headers.value.map(h => [h.key, h.value])), body: body.value },
      response.value
    )
    aiAnalysis.value = data.request_analysis?.analysis || 'Analysis complete.'
    response.value = null
  } catch (e) { aiAnalysis.value = 'AI unavailable.' }
}

function loadFromHistory(h) {
  method.value = h.request.method
  url.value = h.request.url
  body.value = h.request.body
  response.value = h.response
}

function addHeader() { headers.value.push({ key: '', value: '' }) }
function removeHeader(i) { headers.value.splice(i, 1) }
function statusClass(code) {
  if (code >= 500) return 'badge-critical'
  if (code >= 400) return 'badge-high'
  if (code >= 300) return 'badge-medium'
  if (code >= 200) return 'badge-low'
  return 'badge-info'
}
function formatSize(bytes) {
  if (!bytes) return '0 B'
  if (bytes < 1024) return `${bytes} B`
  return `${(bytes/1024).toFixed(1)} KB`
}
</script>
<style scoped>
.request-row { display:flex;align-items:center;gap:8px;padding:4px 12px;cursor:pointer; }
.request-row:hover { background:var(--bg-elevated); }
</style>
