import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { agentsAPI } from '../services/api'
import ws from '../services/websocket'

export const useAgentsStore = defineStore('agents', () => {
  const agents = ref([])
  const findings = ref([])
  const messages = ref([])   // Global AI chat log
  const loading = ref(false)
  const activeTask = ref(null)

  async function fetchStatus() {
    try {
      const { data } = await agentsAPI.getStatus()
      agents.value = data.agents
    } catch (e) { /* ignore */ }
  }

  async function fetchFindings() {
    try {
      const { data } = await agentsAPI.getFindings()
      findings.value = data.findings
    } catch (e) { /* ignore */ }
  }

  async function analyzeTarget(target, objective) {
    loading.value = true
    activeTask.value = { type: 'analysis', target }
    try {
      await agentsAPI.analyzeTarget(target, objective)
      addMessage('system', `Analysis of ${target} started…`)
    } finally {
      loading.value = false
    }
  }

  async function runTask(agent, task, context = {}) {
    loading.value = true
    addMessage('user', `[${agent}] ${task}`)
    try {
      const { data } = await agentsAPI.runTask(agent, task, context)
      addMessage(agent.toLowerCase(), data.result)
      return data.result
    } finally {
      loading.value = false
    }
  }

  function addMessage(role, content) {
    messages.value.push({
      id: Date.now() + Math.random(),
      role,
      content,
      timestamp: new Date().toISOString(),
    })
  }

  // Live agent event wiring
  ws.on('agent_event', (data) => {
    const { agent, event, data: evData } = data
    if (event === 'status_changed') {
      const a = agents.value.find(x => x.name === agent)
      if (a) a.status = evData.status
    }
    if (event === 'task_completed') {
      addMessage(agent, typeof evData.result === 'string' ? evData.result : JSON.stringify(evData))
    }
  })

  return {
    agents, findings, messages, loading, activeTask,
    fetchStatus, fetchFindings, analyzeTarget, runTask, addMessage,
  }
})

export const useProxyStore = defineStore('proxy', () => {
  const running = ref(false)
  const port = ref(8080)
  const interceptorEnabled = ref(false)
  const requestQueue = ref([])
  const proxyLog = ref([])
  const repeaterRequest = ref(null)

  function setRepeaterRequest(req) {
    repeaterRequest.value = req
  }

  function logEntry(entry) {
    proxyLog.value.unshift({ ...entry, timestamp: new Date().toISOString() })
    if (proxyLog.value.length > 500) proxyLog.value.pop()
  }

  // Wire proxy WS events
  ws.on('proxy_request', (data) => logEntry({ type: 'request', ...data.request }))
  ws.on('proxy_response', (data) => logEntry({ type: 'response', ...data.response }))
  ws.on('intercepted_request', (data) => requestQueue.value.unshift(data.request))
  ws.on('request_forwarded', (data) => {
    requestQueue.value = requestQueue.value.filter(r => r.id !== data.request?.id)
  })
  ws.on('request_dropped', (data) => {
    requestQueue.value = requestQueue.value.filter(r => r.id !== data.request?.id)
  })

  return {
    running, port, interceptorEnabled, requestQueue, proxyLog, repeaterRequest,
    logEntry, setRepeaterRequest,
  }
})

export const useTerminalStore = defineStore('terminal', () => {
  const sessions = ref([])
  const activeSessionId = ref(null)

  function addSession(session) {
    sessions.value.push(session)
    activeSessionId.value = session.session_id
  }

  const activeSession = computed(() =>
    sessions.value.find(s => s.session_id === activeSessionId.value)
  )

  return { sessions, activeSessionId, activeSession, addSession }
})
