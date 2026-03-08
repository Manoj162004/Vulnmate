<template>
  <div style="display:flex;height:100%;overflow:hidden">
    <!-- Agent Status Column -->
    <div style="width:240px;border-right:1px solid var(--border);overflow-y:auto;flex-shrink:0">
      <div style="padding:10px 12px;border-bottom:1px solid var(--border);background:var(--bg-surface)">
        <h3 style="margin:0;font-size:14px">🤖 AI Agents</h3>
      </div>
      <div style="padding:8px">
        <div v-for="agent in agentsStore.agents" :key="agent.name"
             class="agent-card" :class="{active: selectedAgent===agent.name}"
             @click="selectedAgent = agent.name">
          <div class="flex items-center gap-2">
            <span class="dot" :class="agent.status"></span>
            <span style="font-size:13px;font-weight:600">{{ agent.name }}</span>
          </div>
          <div class="text-xs text-muted" style="margin-top:4px">{{ agent.status }}</div>
          <div class="text-xs" style="margin-top:2px;display:flex;justify-content:space-between">
            <span>Tasks: {{ agent.task_count }}</span>
            <span style="color:var(--accent-green)">{{ agent.success_rate }}%</span>
          </div>
        </div>
        <div v-if="!agentsStore.agents.length" style="color:var(--text-muted);font-size:12px;padding:8px">
          Backend not connected. Start the FastAPI server.
        </div>
      </div>

      <!-- Target Analysis Form -->
      <div style="margin:8px;border-top:1px solid var(--border);padding-top:10px">
        <div style="font-size:11px;color:var(--text-secondary);margin-bottom:6px;font-weight:600">ANALYZE TARGET</div>
        <input v-model="target" placeholder="https://target.com" style="margin-bottom:6px">
        <input v-model="objective" placeholder="Objective (optional)" style="margin-bottom:8px">
        <button class="btn btn-primary w-full" style="font-size:12px" :disabled="analyzing" @click="runAnalysis">
          {{ analyzing ? '◌ Analyzing…' : '▶ Run Analysis' }}
        </button>
      </div>
    </div>

    <!-- Chat / Activity Log -->
    <div style="flex:1;display:flex;flex-direction:column">
      <!-- Messages -->
      <div ref="messagesEl" style="flex:1;overflow-y:auto;padding:16px;display:flex;flex-direction:column;gap:10px">
        <div v-for="msg in agentsStore.messages" :key="msg.id"
             class="msg-bubble" :class="msg.role">
          <div class="msg-header">
            <span class="msg-role">{{ roleLabel(msg.role) }}</span>
            <span class="text-xs text-muted">{{ formatTime(msg.timestamp) }}</span>
          </div>
          <div class="msg-content">{{ msg.content }}</div>
        </div>
        <div v-if="!agentsStore.messages.length" style="color:var(--text-muted);font-size:13px;text-align:center;margin-top:40px">
          Start an analysis or type a message to the AI crew below.
        </div>
      </div>

      <!-- User Input -->
      <div style="padding:10px 16px;border-top:1px solid var(--border);background:var(--bg-surface);display:flex;gap:8px;flex-shrink:0">
        <select v-model="selectedAgent" style="width:140px;font-size:12px">
          <option value="">Auto (Coordinator)</option>
          <option v-for="a in agentsStore.agents" :key="a.name" :value="a.name.split(' ')[0].toLowerCase()">
            {{ a.name }}
          </option>
        </select>
        <input v-model="userMessage"
               @keydown.enter="sendMessage"
               placeholder="Ask the AI crew anything, or give instructions…"
               style="flex:1">
        <button class="btn btn-primary" :disabled="agentsStore.loading" @click="sendMessage">
          {{ agentsStore.loading ? '◌' : '↑ Send' }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, nextTick, watch } from 'vue'
import { useAgentsStore } from '../stores'

const agentsStore = useAgentsStore()

const selectedAgent = ref('')
const target = ref('')
const objective = ref('Full penetration test')
const userMessage = ref('')
const analyzing = ref(false)
const messagesEl = ref(null)

watch(() => agentsStore.messages.length, () => {
  nextTick(() => { if (messagesEl.value) messagesEl.value.scrollTop = messagesEl.value.scrollHeight })
})

async function runAnalysis() {
  if (!target.value) return
  analyzing.value = true
  try { await agentsStore.analyzeTarget(target.value, objective.value) }
  finally { analyzing.value = false }
}

async function sendMessage() {
  if (!userMessage.value.trim()) return
  const agent = selectedAgent.value || 'coordinator'
  const msg = userMessage.value
  userMessage.value = ''
  await agentsStore.runTask(agent, msg)
}

function roleLabel(role) {
  const map = { user: '👤 You', coordinator: '🎯 Coordinator', terminal: '⌨️ Terminal', traffic: '📡 Traffic', scanner: '🔍 Scanner', exploit: '💥 Exploit', system: '⚙️ System' }
  return map[role] || `🤖 ${role}`
}
function formatTime(ts) { return ts ? new Date(ts).toLocaleTimeString() : '' }
</script>

<style scoped>
.agent-card {
  padding:10px;border:1px solid var(--border);border-radius:var(--radius-sm);
  margin-bottom:6px;cursor:pointer;transition:all 0.1s;
}
.agent-card:hover,.agent-card.active { background:var(--bg-elevated);border-color:var(--accent-blue); }

.msg-bubble { border-radius:var(--radius-md);padding:10px 14px;max-width:90%; }
.msg-bubble.user { background:rgba(56,139,253,0.1);border:1px solid rgba(56,139,253,0.2);align-self:flex-end; }
.msg-bubble.system { background:var(--bg-surface);border:1px solid var(--border);align-self:center;max-width:100%; }
.msg-bubble.coordinator,.msg-bubble.terminal,.msg-bubble.traffic,
.msg-bubble.scanner,.msg-bubble.exploit {
  background:var(--bg-elevated);border:1px solid var(--border);align-self:flex-start;
}
.msg-header { display:flex;justify-content:space-between;align-items:center;margin-bottom:6px; }
.msg-role { font-size:12px;font-weight:700;color:var(--accent-blue); }
.msg-content { font-size:13px;line-height:1.6;white-space:pre-wrap;word-break:break-word; }
</style>
