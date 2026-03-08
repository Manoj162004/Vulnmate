<template>
  <div style="padding:20px;overflow:auto;height:100%">
    <div class="flex items-center justify-between" style="margin-bottom:20px">
      <h2 style="margin:0">🎯 Findings ({{ agentsStore.findings.length }})</h2>
      <div class="flex gap-2">
        <select v-model="filterSev" style="width:120px;font-size:12px">
          <option value="">All Severities</option>
          <option>critical</option><option>high</option><option>medium</option><option>low</option><option>info</option>
        </select>
        <button class="btn btn-ghost" style="font-size:12px" @click="exportFindings">↓ Export JSON</button>
        <button class="btn btn-primary" style="font-size:12px" @click="generateReport">📄 AI Report</button>
      </div>
    </div>

    <!-- Summary badges -->
    <div class="flex gap-3" style="margin-bottom:20px">
      <div v-for="sev in severities" :key="sev.label">
        <span class="badge" :class="`badge-${sev.cls}`" style="font-size:13px;padding:4px 12px">
          {{ sev.count }} {{ sev.label }}
        </span>
      </div>
    </div>

    <!-- Findings table -->
    <div class="card">
      <table class="findings-table">
        <thead>
          <tr>
            <th>Severity</th>
            <th>Agent</th>
            <th>Finding</th>
            <th>Actions</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(f, i) in filtered" :key="i" @click="selected = f" :class="{highlighted: selected===f}">
            <td>
              <span class="badge" :class="`badge-${extractSev(f)}`">{{ extractSev(f) }}</span>
            </td>
            <td style="white-space:nowrap;color:var(--text-secondary)">{{ f.agent }}</td>
            <td style="max-width:400px">
              <span class="truncate" style="display:block">
                {{ typeof f.finding === 'string' ? f.finding : JSON.stringify(f.finding).slice(0, 120) }}
              </span>
            </td>
            <td>
              <div class="flex gap-2">
                <button class="btn btn-ghost" style="font-size:11px" @click.stop="generatePoc(f)">PoC</button>
                <button class="btn btn-ghost" style="font-size:11px" @click.stop="writeBugReport(f)">Report</button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
      <div v-if="!filtered.length" style="padding:24px;text-align:center;color:var(--text-muted)">
        No findings yet. Run an analysis from the AI Agents view.
      </div>
    </div>

    <!-- Detail Side Panel -->
    <div v-if="selected" style="margin-top:20px" class="card">
      <div class="card-header">
        <span>Finding Detail</span>
        <button class="btn btn-ghost" style="font-size:11px" @click="selected=null">✕ Close</button>
      </div>
      <div class="card-body">
        <pre style="font-size:12px;white-space:pre-wrap;word-break:break-word">{{ JSON.stringify(selected, null, 2) }}</pre>
        <div v-if="pocOutput" style="margin-top:12px;padding:12px;background:var(--bg-overlay);border-radius:var(--radius-sm)">
          <div style="font-size:11px;color:var(--accent-blue);margin-bottom:6px">PROOF OF CONCEPT</div>
          <pre style="font-size:12px;white-space:pre-wrap">{{ pocOutput }}</pre>
        </div>
        <div v-if="reportOutput" style="margin-top:12px;padding:12px;background:var(--bg-overlay);border-radius:var(--radius-sm)">
          <div style="font-size:11px;color:var(--accent-green);margin-bottom:6px">BUG REPORT</div>
          <pre style="font-size:12px;white-space:pre-wrap">{{ reportOutput }}</pre>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { useAgentsStore } from '../stores'
import { agentsAPI } from '../services/api'

const agentsStore = useAgentsStore()
const filterSev = ref('')
const selected = ref(null)
const pocOutput = ref('')
const reportOutput = ref('')

const filtered = computed(() => {
  if (!filterSev.value) return agentsStore.findings
  return agentsStore.findings.filter(f => extractSev(f) === filterSev.value)
})

const severities = computed(() => {
  const counts = { critical:0, high:0, medium:0, low:0, info:0 }
  agentsStore.findings.forEach(f => {
    const s = extractSev(f)
    if (s in counts) counts[s]++
  })
  return [
    { label: 'Critical', cls: 'critical', count: counts.critical },
    { label: 'High', cls: 'high', count: counts.high },
    { label: 'Medium', cls: 'medium', count: counts.medium },
    { label: 'Low', cls: 'low', count: counts.low },
    { label: 'Info', cls: 'info', count: counts.info },
  ]
})

function extractSev(f) {
  const s = JSON.stringify(f.finding || '').toLowerCase()
  if (s.includes('critical')) return 'critical'
  if (s.includes('high')) return 'high'
  if (s.includes('medium')) return 'medium'
  return 'low'
}

async function generatePoc(f) {
  selected.value = f; pocOutput.value = 'Generating PoC…'
  try {
    const { data } = await agentsAPI.generatePoc(f.finding || f)
    pocOutput.value = data.poc
  } catch { pocOutput.value = 'AI unavailable.' }
}

async function writeBugReport(f) {
  selected.value = f; reportOutput.value = 'Writing report…'
  try {
    const { data } = await agentsAPI.writeBugReport(f.finding || f)
    reportOutput.value = data.report
  } catch { reportOutput.value = 'AI unavailable.' }
}

async function generateReport() {
  try {
    const { data } = await agentsAPI.runTask('scanner', 'Generate a comprehensive report of all findings', { findings: agentsStore.findings })
    agentsStore.addMessage('scanner', data.result)
    alert('Report added to AI Agents chat.')
  } catch (e) { alert('AI unavailable.') }
}

function exportFindings() {
  const blob = new Blob([JSON.stringify(agentsStore.findings, null, 2)], { type: 'application/json' })
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = `vulnmate-findings-${Date.now()}.json`
  a.click()
}
</script>

<style scoped>
.findings-table { width:100%;border-collapse:collapse; }
.findings-table th { padding:8px 12px;text-align:left;font-size:11px;color:var(--text-secondary);border-bottom:1px solid var(--border);font-weight:600;text-transform:uppercase;letter-spacing:0.5px; }
.findings-table td { padding:8px 12px;border-bottom:1px solid var(--border);font-size:13px;vertical-align:middle; }
.findings-table tr:hover td,.findings-table tr.highlighted td { background:var(--bg-elevated); }
</style>
