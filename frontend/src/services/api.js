/**
 * API Service - Axios-based REST client for the VulnMate backend
 */
import axios from 'axios'

const BASE_URL = 'http://localhost:8000'

const api = axios.create({
  baseURL: `${BASE_URL}/api`,
  timeout: 60000,
  headers: { 'Content-Type': 'application/json' },
})

// ── Terminal ──────────────────────────────────────────────────────────────
export const terminalAPI = {
  createSession: () => api.post('/terminal/session'),
  listSessions: () => api.get('/terminal/sessions'),
  destroySession: (id) => api.delete(`/terminal/session/${id}`),
  execute: (command, sessionId = null, safeMode = false, timeout = 30) =>
    api.post('/terminal/execute', { command, session_id: sessionId, safe_mode: safeMode, timeout }),
  getHistory: (sessionId) => api.get(`/terminal/history/${sessionId}`),
}

// ── Proxy ─────────────────────────────────────────────────────────────────
export const proxyAPI = {
  start: (host = '127.0.0.1', port = 8080) => api.post('/proxy/start', { host, port }),
  stop: () => api.post('/proxy/stop'),
  status: () => api.get('/proxy/status'),

  // Interceptor
  enableInterceptor: () => api.post('/proxy/interceptor/enable'),
  disableInterceptor: () => api.post('/proxy/interceptor/disable'),
  toggleInterceptor: (enabled) => api.post('/proxy/interceptor/toggle', { enabled }),
  getQueue: () => api.get('/proxy/interceptor/queue'),
  forwardRequest: (requestId, modified = null) =>
    api.post('/proxy/interceptor/forward', { request_id: requestId, modified }),
  dropRequest: (requestId) =>
    api.post('/proxy/interceptor/drop', { request_id: requestId }),
  clearQueue: () => api.delete('/proxy/interceptor/queue'),
}

// ── Repeater ──────────────────────────────────────────────────────────────
export const repeaterAPI = {
  send: (method, url, headers = {}, body = null, params = {}) =>
    api.post('/repeater/send', { method, url, headers, body, params }),
  getHistory: (limit = 100) => api.get('/repeater/history', { params: { limit } }),
  clearHistory: () => api.delete('/repeater/history'),
}

// ── AI Agents ─────────────────────────────────────────────────────────────
export const agentsAPI = {
  getStatus: () => api.get('/ai/agents/status'),
  analyzeTarget: (target, objective = 'Full penetration test') =>
    api.post('/ai/analyze', { target, objective }),
  runTask: (agent, task, context = {}) =>
    api.post('/ai/task', { agent, task, context }),
  analyzeTraffic: (request, response = null) =>
    api.post('/ai/analyze-traffic', { request, response }),
  craftPayload: (vulnType, context = {}) =>
    api.post('/ai/craft-payload', { vuln_type: vulnType, context }),
  generatePoc: (vulnerability) =>
    api.post('/ai/generate-poc', { vulnerability }),
  writeBugReport: (finding) =>
    api.post('/ai/bug-report', { finding }),
  getFindings: () => api.get('/ai/findings'),
}

export default api
