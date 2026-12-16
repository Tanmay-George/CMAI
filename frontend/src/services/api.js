/**
 * Centralized API service layer for CampusMind AI.
 * Browser never calls ML Python code directly — always speaks HTTPS/JSON to FastAPI.
 * Uses relative `/api` paths by default for unified same-origin deployment on Infriqa.
 */

const API_BASE = (import.meta.env.VITE_API_URL || '').replace(/\/$/, '')

async function request(path, options = {}) {
  const url = `${API_BASE}${path}`
  const isFormData = options.body instanceof FormData
  const headers = isFormData
    ? { ...(options.headers || {}) }
    : { 'Content-Type': 'application/json', ...(options.headers || {}) }

  const res = await fetch(url, { ...options, headers })
  const text = await res.text()
  let data = null
  try {
    data = text ? JSON.parse(text) : null
  } catch {
    data = { detail: text || `HTTP ${res.status}` }
  }

  if (!res.ok) {
    const errMsg =
      typeof data?.detail === 'string'
        ? data.detail
        : data?.detail?.message || data?.message || `Request failed (${res.status})`
    const err = new Error(errMsg)
    err.status = res.status
    err.payload = data
    throw err
  }
  return data
}

export const api = {
  // Campus Digital Twin
  getOverview: () => request('/api/campus/overview'),
  getSustainability: () => request('/api/campus/sustainability'),
  getArchitecture: () => request('/api/campus/architecture'),

  // Buildings
  getBuildings: () => request('/api/buildings'),
  getBuildingDetail: (id) => request(`/api/buildings/${id}`),

  // Energy & CSV Ingestion
  getEnergyHistory: ({ buildingId, hours = 168 } = {}) => {
    const params = new URLSearchParams({ hours: String(hours) })
    if (buildingId) params.set('building_id', String(buildingId))
    return request(`/api/energy/history?${params}`)
  },
  getEnergySummary: (days = 7) => request(`/api/energy/summary?days=${days}`),
  getUploads: () => request('/api/energy/uploads'),
  uploadEnergyCsv: (file) => {
    const fd = new FormData()
    fd.append('file', file)
    return request('/api/energy/upload', { method: 'POST', body: fd })
  },

  // Predictions & ML Metrics
  runPredictions: ({ buildingId = null, horizonHours = 24 } = {}) =>
    request('/api/predictions/run', {
      method: 'POST',
      body: JSON.stringify({ building_id: buildingId, horizon_hours: horizonHours }),
    }),
  getLatestPredictions: (buildingId) => {
    const q = buildingId ? `?building_id=${buildingId}` : ''
    return request(`/api/predictions/latest${q}`)
  },
  getModelMetrics: () => request('/api/predictions/metrics'),

  // Anomalies
  getAnomalies: ({ buildingId, severity, status } = {}) => {
    const params = new URLSearchParams()
    if (buildingId) params.set('building_id', String(buildingId))
    if (severity && severity !== 'all') params.set('severity', severity)
    if (status && status !== 'all') params.set('status', status)
    return request(`/api/anomalies?${params}`)
  },
  getAnomalyDetail: (id) => request(`/api/anomalies/${id}`),
  detectAnomalies: ({ buildingId = null, hoursBack = 168, zThreshold = 2.5, minDeviationPct = 28.0 } = {}) =>
    request('/api/anomalies/detect', {
      method: 'POST',
      body: JSON.stringify({
        building_id: buildingId,
        hours_back: hoursBack,
        z_threshold: zThreshold,
        min_deviation_pct: minDeviationPct,
      }),
    }),
  simulateAnomaly: (scenario) =>
    request('/api/anomalies/simulate', {
      method: 'POST',
      body: JSON.stringify({ scenario }),
    }),

  // AI Investigation Agent
  investigateAnomaly: (anomalyId, forceFallback = false) =>
    request('/api/agents/investigate', {
      method: 'POST',
      body: JSON.stringify({ anomaly_id: anomalyId, force_fallback: forceFallback }),
    }),
  getInvestigations: (anomalyId) =>
    request(`/api/agents/investigations${anomalyId ? `?anomaly_id=${anomalyId}` : ''}`),

  // Maintenance Tickets
  getTickets: ({ status, priority, buildingId } = {}) => {
    const params = new URLSearchParams()
    if (status && status !== 'all') params.set('status', status)
    if (priority && priority !== 'all') params.set('priority', priority)
    if (buildingId) params.set('building_id', String(buildingId))
    return request(`/api/tickets?${params}`)
  },
  createTicket: (payload) =>
    request('/api/tickets', { method: 'POST', body: JSON.stringify(payload) }),
  updateTicket: (id, payload) =>
    request(`/api/tickets/${id}`, { method: 'PATCH', body: JSON.stringify(payload) }),
  getTicketVerification: (id) => request(`/api/tickets/${id}/verification`),

  // Operations & Health (Infriqa Operate Pillar)
  getHealth: () => request('/api/health'),
  getOps: () => request('/api/ops'),
  getOpsLogs: (limit = 40) => request(`/api/ops/logs?limit=${limit}`),
  runBenchmark: () => request('/api/ops/benchmark', { method: 'POST' }),
}
