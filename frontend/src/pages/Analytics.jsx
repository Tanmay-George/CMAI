import React, { useEffect, useState } from 'react'
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from 'recharts'
import { LineChart, SlidersHorizontal, Info, Target } from 'lucide-react'
import { api } from '../services/api'
import { GlassCard } from '../components/GlassCard'
import { StatusBadge } from '../components/StatusBadge'
import { LoadingState } from '../components/States'

export default function Analytics() {
  const [metrics, setMetrics] = useState(null)
  const [zThresh, setZThresh] = useState(2.5)
  const [scanResult, setScanResult] = useState(null)
  const [scanning, setScanning] = useState(false)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    api.getModelMetrics().then(setMetrics).finally(() => setLoading(false))
  }, [])

  const runThresholdTest = async () => {
    setScanning(true)
    try {
      const res = await api.detectAnomalies({ hoursBack: 168, zThreshold: Number(zThresh) })
      setScanResult(res)
    } finally {
      setScanning(false)
    }
  }

  if (loading) return <LoadingState label="Loading ML evaluation metrics…" />
  if (!metrics) return null

  const ae = metrics.anomaly_evaluation

  return (
    <div className="space-y-4 pb-6">
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <GlassCard strong className="p-4">
          <p className="text-[10px] uppercase tracking-wider text-cyan-300 font-bold">Holdout MAE</p>
          <p className="text-3xl font-bold font-mono text-white mt-1">{metrics.overall.mae_kwh} <span className="text-sm text-slate-400">kWh</span></p>
          <p className="text-[10px] text-slate-400 mt-1">Chronological 80/20 split</p>
        </GlassCard>
        <GlassCard className="p-4">
          <p className="text-[10px] uppercase tracking-wider text-cyan-300 font-bold">Holdout RMSE</p>
          <p className="text-3xl font-bold font-mono text-white mt-1">{metrics.overall.rmse_kwh} <span className="text-sm text-slate-400">kWh</span></p>
          <p className="text-[10px] text-slate-400 mt-1">{metrics.test_samples} unseen test rows</p>
        </GlassCard>
        <GlassCard className="p-4">
          <p className="text-[10px] uppercase tracking-wider text-emerald-300 font-bold">Holdout R²</p>
          <p className="text-3xl font-bold font-mono text-emerald-300 mt-1">{metrics.overall.r2}</p>
          <p className="text-[10px] text-slate-400 mt-1">{metrics.model_name}</p>
        </GlassCard>
        <GlassCard className="p-4">
          <p className="text-[10px] uppercase tracking-wider text-violet-300 font-bold">Anomaly Recall / Prec.</p>
          <p className="text-2xl font-bold font-mono text-white mt-1">
            {(ae.recall * 100).toFixed(0)}% / {(ae.precision * 100).toFixed(0)}%
          </p>
          <p className="text-[10px] text-slate-400 mt-1">
            {ae.true_positives}/{ae.injected_scenarios_in_holdout} caught · {ae.false_positives_on_holdout} FP
          </p>
        </GlassCard>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <GlassCard className="lg:col-span-6 p-5">
          <h2 className="text-xs font-bold uppercase tracking-[0.14em] text-cyan-200 flex items-center gap-1.5 mb-3">
            <LineChart className="w-4 h-4 text-cyan-400" /> Per-Building Holdout Error (kWh)
          </h2>
          <div className="h-[260px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={metrics.per_building}>
                <CartesianGrid stroke="rgba(56,189,248,0.08)" strokeDasharray="3 3" />
                <XAxis dataKey="building_name" tick={{ fill: '#cbd5e1', fontSize: 10 }} />
                <YAxis tick={{ fill: '#94a3b8', fontSize: 10 }} />
                <Tooltip contentStyle={{ background: '#041225', border: '1px solid rgba(34,211,238,0.35)', borderRadius: 10, fontSize: 11 }} />
                <Bar dataKey="mae_kwh" name="MAE kWh" fill="#22d3ee" radius={[6, 6, 0, 0]} />
                <Bar dataKey="rmse_kwh" name="RMSE kWh" fill="#10b981" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>

        <GlassCard className="lg:col-span-6 p-5">
          <h2 className="text-xs font-bold uppercase tracking-[0.14em] text-cyan-200 flex items-center gap-1.5 mb-3">
            <Target className="w-4 h-4 text-emerald-400" /> Top Model Feature Importances
          </h2>
          <div className="h-[260px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={metrics.feature_importances.slice(0, 8)} layout="vertical" margin={{ left: 30 }}>
                <CartesianGrid stroke="rgba(56,189,248,0.08)" strokeDasharray="3 3" />
                <XAxis type="number" tick={{ fill: '#94a3b8', fontSize: 10 }} />
                <YAxis type="category" dataKey="feature" tick={{ fill: '#cbd5e1', fontSize: 10 }} width={112} />
                <Tooltip contentStyle={{ background: '#041225', border: '1px solid rgba(34,211,238,0.35)', borderRadius: 10, fontSize: 11 }} />
                <Bar dataKey="importance" name="Importance" fill="#38bdf8" radius={[0, 6, 6, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>
      </div>

      {/* Live Anomaly Threshold Tuner */}
      <GlassCard strong className="p-5 flex flex-wrap items-center justify-between gap-4">
        <div className="space-y-1 max-w-xl">
          <h3 className="text-xs font-bold uppercase tracking-[0.14em] text-cyan-200 flex items-center gap-1.5">
            <SlidersHorizontal className="w-4 h-4 text-cyan-400" /> Live Contextual Z-Score Sensitivity Tuner
          </h3>
          <p className="text-xs text-slate-400">
            Re-run contextual anomaly detection across the last 7 days with a custom z-score threshold to observe sensitivity vs false positives.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-4">
          <div className="flex items-center gap-3">
            <input
              type="range"
              min="1.8"
              max="4.5"
              step="0.1"
              value={zThresh}
              onChange={(e) => setZThresh(Number(e.target.value))}
              className="accent-cyan-400 w-36"
            />
            <span className="font-mono text-sm font-bold text-cyan-200 whitespace-nowrap min-w-[60px]">z ≥ {zThresh.toFixed(1)}</span>
          </div>
          <button
            onClick={runThresholdTest}
            disabled={scanning}
            className="px-4 py-2 rounded-lg bg-cyan-500/25 hover:bg-cyan-500/35 border border-cyan-400/50 text-xs font-bold text-white"
          >
            {scanning ? 'Scanning…' : 'Test Threshold'}
          </button>
        </div>
        {scanResult && (
          <div className="w-full pt-3 border-t border-cyan-500/15 text-xs font-mono text-emerald-300">
            Scanned {scanResult.scanned_readings} readings at z ≥ {scanResult.z_threshold} → flagged {scanResult.detected} contextual anomalies ({scanResult.newly_stored} newly stored).
          </div>
        )}
      </GlassCard>

      {/* Honest Methodology & Limitations */}
      <GlassCard className="p-5 space-y-2">
        <div className="flex items-center justify-between">
          <h3 className="text-xs font-bold uppercase tracking-[0.14em] text-cyan-200 flex items-center gap-1.5">
            <Info className="w-4 h-4 text-amber-300" /> Evaluation Disclosure & Known Limitations
          </h3>
          <StatusBadge value="synthetic" label="Real Measured Metrics" />
        </div>
        <p className="text-xs text-slate-300">{metrics.dataset_disclosure}</p>
        <ul className="list-disc list-inside text-xs text-slate-400 space-y-1 pt-1">
          {metrics.limitations.map((l, i) => (
            <li key={i}>{l}</li>
          ))}
        </ul>
      </GlassCard>
    </div>
  )
}
