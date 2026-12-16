import React, { useCallback, useEffect, useState } from 'react'
import { BrowserRouter, Route, Routes, useLocation } from 'react-router-dom'
import { api } from './services/api'
import { Sidebar } from './components/Sidebar'
import { TopBar } from './components/TopBar'
import { AlertTicker } from './components/AlertTicker'
import { ErrorBoundary } from './components/ErrorBoundary'
import Overview from './pages/Overview'
import Buildings from './pages/Buildings'
import Utilities from './pages/Utilities'
import Investigation from './pages/Investigation'
import Maintenance from './pages/Maintenance'
import Sustainability from './pages/Sustainability'
import Analytics from './pages/Analytics'
import Operations from './pages/Operations'

const PAGE_META = {
  '/': { title: 'SMART UNIVERSITY OPERATIONS', subtitle: 'Campus Digital Twin · Real-time Monitoring & Optimization Platform' },
  '/buildings': { title: 'BUILDINGS & FORECASTS', subtitle: 'Per-building load profiles, schedules, air quality & 24h ML forecasts' },
  '/utilities': { title: 'UTILITIES & CSV INGESTION', subtitle: 'Meter data upload, validation audits, chiller plant & batch prediction' },
  '/investigation': { title: 'AI INVESTIGATION CENTER', subtitle: 'Contextual anomalies, verified facts vs hypotheses & recommended checks' },
  '/maintenance': { title: 'MAINTENANCE WORKFLOW', subtitle: 'Ticket dispatch, status tracking & post-resolution baseline verification' },
  '/sustainability': { title: 'SUSTAINABILITY & TELEMETRY', subtitle: 'Energy savings vs static ref, CO₂e estimate, greywater & AQI' },
  '/analytics': { title: 'ML EVALUATION & ANALYTICS', subtitle: 'Chronological holdout MAE / RMSE / R², feature importances & z-score tuning' },
  '/operations': { title: 'OPERATIONS & INFRIQA OPS', subtitle: 'Service health, deployment topology, SQL index benchmark & request logs' },
}

function AppShell() {
  const location = useLocation()
  const [mobileMenu, setMobileMenu] = useState(false)
  const [overview, setOverview] = useState(null)
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [error, setError] = useState('')

  const fetchOverview = useCallback(async (isManual = false) => {
    if (isManual) setRefreshing(true)
    try {
      const res = await api.getOverview()
      setOverview(res)
      setError('')
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
      setRefreshing(false)
    }
  }, [])

  useEffect(() => {
    fetchOverview()
  }, [fetchOverview])

  const meta = PAGE_META[location.pathname] || PAGE_META['/']

  return (
    <div className="min-h-screen h-screen flex overflow-hidden cyber-grid-bg text-slate-100">
      <Sidebar openMobile={mobileMenu} onCloseMobile={() => setMobileMenu(false)} />

      <div className="flex-1 min-w-0 flex flex-col overflow-hidden">
        <TopBar
          title={meta.title}
          subtitle={meta.subtitle}
          onMenuClick={() => setMobileMenu(true)}
          onRefresh={() => fetchOverview(true)}
          refreshing={refreshing}
        />

        <main className="flex-1 overflow-y-auto px-4 lg:px-6 pt-4">
          <ErrorBoundary>
            <Routes>
              <Route
                path="/"
                element={<Overview data={overview} loading={loading} error={error} onRetry={() => fetchOverview(true)} />}
              />
              <Route path="/buildings" element={<Buildings />} />
              <Route path="/utilities" element={<Utilities />} />
              <Route path="/investigation" element={<Investigation />} />
              <Route path="/maintenance" element={<Maintenance />} />
              <Route path="/sustainability" element={<Sustainability />} />
              <Route path="/analytics" element={<Analytics />} />
              <Route path="/operations" element={<Operations />} />
              <Route
                path="*"
                element={<Overview data={overview} loading={loading} error={error} onRetry={() => fetchOverview(true)} />}
              />
            </Routes>
          </ErrorBoundary>
        </main>

        <AlertTicker ticker={overview?.ticker || []} />
      </div>
    </div>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <AppShell />
    </BrowserRouter>
  )
}
