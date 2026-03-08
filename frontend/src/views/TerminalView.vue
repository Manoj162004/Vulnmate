<template>
  <div style="display:flex;flex-direction:column;height:100%;overflow:hidden">
    <!-- Toolbar -->
    <div style="padding:8px 16px;background:var(--bg-surface);border-bottom:1px solid var(--border);display:flex;align-items:center;gap:10px;flex-shrink:0">
      <h3 style="margin:0">⌨️ Terminal</h3>
      <div class="text-xs text-muted">Session: {{ sessionId || 'None' }}</div>
      <div style="margin-left:auto;display:flex;gap:8px">
        <label style="display:flex;align-items:center;gap:6px;font-size:12px">
          <input type="checkbox" v-model="safeMode"> Safe Mode
        </label>
        <button class="btn btn-ghost" style="font-size:12px" @click="newSession">+ New Session</button>
        <button class="btn btn-ghost" style="font-size:12px" @click="clearOutput">Clear</button>
      </div>
    </div>

    <!-- Terminal Output -->
    <div ref="outputEl"
         style="flex:1;overflow-y:auto;padding:12px;background:#0d1117;font-family:var(--font-mono);font-size:13px;line-height:1.5">
      <div v-for="(line, i) in outputLines" :key="i"
           :style="{color: lineColor(line)}">{{ line }}</div>
      <div v-if="!outputLines.length" style="color:var(--text-muted)">
        Terminal ready. Type a command below or click "+ New Session" to start.
      </div>
    </div>

    <!-- AI Suggestion Panel -->
    <div v-if="aiSuggestion" style="padding:8px 16px;background:rgba(56,139,253,0.07);border-top:1px solid rgba(56,139,253,0.2);font-size:12px">
      <span style="color:var(--accent-blue);font-weight:600">💡 AI Suggestion: </span>{{ aiSuggestion }}
    </div>

    <!-- Input -->
    <div style="padding:8px 12px;background:var(--bg-surface);border-top:1px solid var(--border);display:flex;gap:8px;flex-shrink:0">
      <span style="color:var(--accent-green);font-family:var(--font-mono);font-size:13px;padding:5px 0">$</span>
      <input
        v-model="command"
        @keydown.enter="runCommand"
        @keydown.up="historyUp"
        @keydown.down="historyDown"
        @keydown.tab.prevent="tabComplete"
        placeholder="Enter command… (↑↓ history, Tab AI-complete)"
        style="flex:1;background:transparent;border:none;color:var(--text-primary);font-family:var(--font-mono);font-size:13px;outline:none"
        spellcheck="false"
        autocomplete="off"
        ref="inputEl"
      >
      <button class="btn btn-primary" style="font-size:12px" :disabled="running" @click="runCommand">
        {{ running ? '◌' : '▶ Run' }}
      </button>
      <button class="btn btn-ghost" style="font-size:12px" @click="askAI">🤖 AI</button>
    </div>
  </div>
</template>

<script setup>
import { ref, nextTick } from 'vue'
import { terminalAPI, agentsAPI } from '../services/api'

const sessionId = ref(null)
const command = ref('')
const outputLines = ref([])
const running = ref(false)
const safeMode = ref(false)
const aiSuggestion = ref('')
const historyBuf = ref([])
const historyIdx = ref(-1)
const outputEl = ref(null)
const inputEl = ref(null)

async function newSession() {
  try {
    const { data } = await terminalAPI.createSession()
    sessionId.value = data.session_id
    outputLines.value.push(`[VulnMate] Session started: ${data.session_id}`)
    scroll()
  } catch (e) {
    outputLines.value.push(`[ERROR] Could not create session: ${e.message}`)
  }
}

async function runCommand() {
  if (!command.value.trim() || running.value) return

  const cmd = command.value.trim()
  outputLines.value.push(`$ ${cmd}`)
  historyBuf.value.unshift(cmd)
  historyIdx.value = -1
  command.value = ''
  running.value = true
  aiSuggestion.value = ''

  try {
    if (!sessionId.value) await newSession()
    const { data } = await terminalAPI.execute(cmd, sessionId.value, safeMode.value, 60)
    const lines = data.output.split('\n').filter(Boolean)
    outputLines.value.push(...lines)
  } catch (e) {
    const detail = e.response?.data?.detail || e.message
    outputLines.value.push(`[ERROR] ${detail}`)
  } finally {
    running.value = false
    await nextTick(); scroll()
  }
}

async function askAI() {
  if (!outputLines.value.length) return
  const context = outputLines.value.slice(-20).join('\n')
  try {
    const { data } = await agentsAPI.runTask('terminal', `Suggest the next command based on: ${context}`)
    aiSuggestion.value = data.result?.slice(0, 200)
  } catch (e) { aiSuggestion.value = 'AI unavailable' }
}

function tabComplete() {
  if (aiSuggestion.value) {
    const match = aiSuggestion.value.match(/`([^`]+)`/)
    if (match) command.value = match[1]
  }
}

function historyUp() {
  if (historyIdx.value < historyBuf.value.length - 1) {
    historyIdx.value++
    command.value = historyBuf.value[historyIdx.value]
  }
}
function historyDown() {
  if (historyIdx.value > 0) {
    historyIdx.value--
    command.value = historyBuf.value[historyIdx.value]
  } else {
    historyIdx.value = -1
    command.value = ''
  }
}

function clearOutput() { outputLines.value = [] }
function scroll() { if (outputEl.value) outputEl.value.scrollTop = outputEl.value.scrollHeight }

function lineColor(line) {
  if (line.startsWith('$')) return 'var(--accent-cyan)'
  if (line.includes('[ERROR]') || line.includes('error')) return 'var(--accent-red)'
  if (line.includes('[VulnMate]')) return 'var(--accent-blue)'
  if (line.includes('[TIMEOUT]')) return 'var(--accent-orange)'
  return 'var(--text-primary)'
}
</script>
