import React, { useEffect, useState } from 'react'
import {
  Activity,
  Database,
  Cpu,
  Bot,
  Gauge,
  Server,
  ArrowRight,
  Play,
  RefreshCw,
  ScrollText,
} from 'lucide-react'
import { api } from '../services/api'
import { GlassCard } from '../components/GlassCard'
import { StatusBadge } from '../components/StatusBadge'
import { LoadingState } from '../components/States'

export default function Operations() {
  const [health, setHealth] = useState(null)
  const [ops, setOps] = useState(null)
  const [arch, setArch] = useState(null)
  const [logs, setLogs] = useState([])
  const [bench, setBench] = useState(null)
  const [benchBusy, setBenchBusy] = useState(false)
  const [loading, setLoading] = useState(true)

  const refresh = () => {
    Promise.all([api.getHealth(), api.getOps(), api.getArchitecture(), api.getOpsLogs(30)])
      .then(([h, o, a, l]) => {
        setHealth(h)
        setOps(o)
        setArch(a)
        setLogs(l.items || [])
      })
      .finally(() => setLoading(false))
  }

  useEffect(() => {
    refresh()
  }, [])

  const handleBenchmark = async () => {
    setBenchBusy(true)
    try {
      const res = await api.runBenchmark()
      setBench(res)
      refresh()
    } finally {
      setBenchBusy(false)
    }
  }

  if (loading) return <LoadingState label="Loading live operations telemetry…" />

  return (
    <div className="space-y-4 pb-6">
      {/* Top Health & Service Status Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <GlassCard strong className="p-4">
          <div className="flex items-center justify-between">
            <span className="text-[10px] uppercase tracking-wider text-cyan-300 font-bold flex items-center gap-1.5">
              <Server className="w-3.5 h-3.5" /> API Service
            </span>
            <StatusBadge value={health?.status} />
          </div>
          <p className="text-2xl font-bold font-mono text-white mt-2">
            {ops?.traffic?.avg_latency_ms ?? 0} <span className="text-xs text-slate-400">ms avg</span>
          </p>
          <p className="text-[10px] text-slate-400 mt-1 font-mono">
            p95: {ops?.traffic?.p95_latency_ms ?? 0} ms · Err: {ops?.traffic?.error_rate_pct ?? 0}%
          </p>
        </GlassCard>

        <GlassCard className="p-4">
          <div className="flex items-center justify-between">
            <span className="text-[10px] uppercase tracking-wider text-cyan-300 font-bold flex items-center gap-1.5">
              <Database className="w-3.5 h-3.5" /> Database ({health?.checks?.database?.dialect})
            </span>
            <StatusBadge value={health?.checks?.database?.ok ? 'healthy' : 'unhealthy'} />
          </div>
          <p className="text-2xl font-bold font-mono text-white mt-2">
            {health?.checks?.database?.latency_ms ?? 0} <span className="text-xs text-slate-400">ms ping</span>
          </p>
          <p className="text-[10px] text-slate-400 mt-1 font-mono">
            {ops?.counts?.energy_readings?.toLocaleString()} readings · {ops?.counts?.maintenance_tickets} tickets
          </p>
        </GlassCard>

        <GlassCard className="p-4">
          <div className="flex items-center justify-between">
            <span className="text-[10px] uppercase tracking-wider text-emerald-300 font-bold flex items-center gap-1.5">
              <Cpu className="w-3.5 h-3.5" /> ML Runtime
            </span>
            <StatusBadge value={ops?.ml?.loaded ? 'healthy' : 'degraded'} />
          </div>
          <p className="text-base font-bold font-mono text-white mt-2 truncate">{ops?.ml?.model_name}</p>
          <p className="text-[10px] text-slate-400 mt-1 font-mono">
            Load: {ops?.ml?.load_time_ms} ms · Infer: {ops?.ml?.avg_inference_ms} ms ({ops?.ml?.inference_count} calls)
          </p>
        </GlassCard>

        <GlassCard className="p-4">
          <div className="flex items-center justify-between">
            <span className="text-[10px] uppercase tracking-wider text-violet-300 font-bold flex items-center gap-1.5">
              <Bot className="w-3.5 h-3.5" /> Investigation Agent
            </span>
            <StatusBadge value={ops?.llm?.active_mode} label={ops?.llm?.active_mode === 'llm' ? 'LLM Live' : 'Fallback'} />
          </div>
          <p className="text-2xl font-bold font-mono text-white mt-2">
            {ops?.llm?.fallback_rate_pct}% <span className="text-xs text-slate-400">fallback</span>
          </p>
          <p className="text-[10px] text-slate-400 mt-1 font-mono">
            {ops?.llm?.fallback_investigations}/{ops?.llm?.total_investigations} safe rule-engine runs
          </p>
        </GlassCard>
      </div>

      {/* Live Infriqa Architecture Topology Map */}
      {arch && (
        <GlassCard className="p-5">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
            <div>
              <h2 className="text-xs font-bold uppercase tracking-[0.14em] text-cyan-200 flex items-center gap-1.5">
                <Activity className="w-4 h-4 text-cyan-400" /> Deployment Topology — {arch.deployment_target}
              </h2>
              <p className="text-[11px] text-slate-400 mt-0.5">Live service dependency map mirroring Infriqa repository orchestration</p>
            </div>
            <button
              onClick={refresh}
              className="flex items-center gap-1 px-2.5 py-1 rounded-lg bg-cyan-500/15 border border-cyan-400/30 text-[11px] text-cyan-200"
            >
              <RefreshCw className="w-3 h-3" /> Poll Health
            </button>
          </div>
          <div className="flex flex-wrap items-center justify-center gap-2 lg:gap-3">
            {arch.nodes.map((n, i) => (
              <React.Fragment key={n.id}>
                <div className="min-w-[165px] flex-1 max-w-[230px] p-3 rounded-xl bg-[#041022]/90 border border-cyan-400/30 text-center">
                  <div className="flex justify-center mb-1.5">
                    <StatusBadge value={n.status === 'active' ? 'operational' : 'warning'} label={n.layer} />
                  </div>
                  <p className="text-xs font-bold text-white">{n.label}</p>
                  <p className="text-[10px] text-slate-400 mt-1">{n.role}</p>
                </div>
                {i < arch.nodes.length - 1 && (
                  <ArrowRight className="w-4 h-4 text-cyan-400/60 hidden sm:block shrink-0" />
                )}
              </React.Fragment>
            ))}
          </div>
        </GlassCard>
      )}

      {/* Real Measured DB Index Optimization Experiment */}
      <GlassCard strong className="p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-xs font-bold uppercase tracking-[0.14em] text-cyan-200 flex items-center gap-1.5">
              <Gauge className="w-4 h-4 text-emerald-400" /> Live Query Index Benchmark (Real Measurement)
            </h2>
            <p className="text-xs text-slate-400 mt-0.5">
              Compares an unoptimized full-table scan vs composite index <code className="text-cyan-300">ix_energy_building_ts</code> plus single ML inference latency.
            </p>
          </div>
          <button
            onClick={handleBenchmark}
            disabled={benchBusy}
            className="flex items-center gap-1.5 px-4 py-2 rounded-lg bg-gradient-to-r from-cyan-500/25 to-emerald-500/20 hover:from-cyan-500/35 hover:to-emerald-500/30 border border-cyan-400/45 text-xs font-bold text-white"
          >
            <Play className="w-3.5 h-3.5" /> {benchBusy ? 'Benchmarking…' : 'Run Live Benchmark'}
          </button>
        </div>

        {bench && (
          <div className="grid grid-cols-1 md:grid-cols-4 gap-3 font-mono text-xs">
            <div className="p-3 rounded-lg bg-[#041022] border border-rose-500/25">
              <p className="text-[10px] font-sans text-slate-400">Full Scan (Python filter)</p>
              <p className="text-xl font-bold text-rose-300 mt-1">{bench.unoptimized_full_scan_ms} ms</p>
              <p className="text-[10px] text-slate-500">{bench.total_readings_scanned} rows read</p>
            </div>
            <div className="p-3 rounded-lg bg-[#041022] border border-emerald-500/25">
              <p className="text-[10px] font-sans text-slate-400">Composite Indexed Query</p>
              <p className="text-xl font-bold text-emerald-300 mt-1">{bench.indexed_query_ms} ms</p>
              <p className="text-[10px] text-slate-500">{bench.matched_rows} rows returned</p>
            </div>
            <div className="p-3 rounded-lg bg-[#041022] border border-cyan-500/25">
              <p className="text-[10px] font-sans text-slate-400">Measured Speedup</p>
              <p className="text-xl font-bold text-cyan-200 mt-1">{bench.speedup_factor}×</p>
              <p className="text-[10px] text-slate-500">{bench.database_dialect}</p>
            </div>
            <div className="p-3 rounded-lg bg-[#041022] border border-violet-500/25">
              <p className="text-[10px] font-sans text-slate-400">Single ML Prediction</p>
              <p className="text-xl font-bold text-violet-200 mt-1">{bench.ml_single_prediction_ms ?? '—'} ms</p>
              <p className="text-[10px] text-slate-500">in-process joblib</p>
            </div>
            <div className="md:col-span-4 p-2.5 rounded-lg bg-slate-900/70 border border-cyan-500/15 text-[10px] text-slate-300">
              <strong className="text-cyan-300">EXPLAIN PLAN:</strong> {bench.explain_plan}
            </div>
          </div>
        )}
      </GlassCard>

      {/* Persisted Request Logs */}
      <GlassCard className="p-5">
        <div className="flex items-center justify-between mb-3">
          <h2 className="text-xs font-bold uppercase tracking-[0.14em] text-cyan-200 flex items-center gap-1.5">
            <ScrollText className="w-4 h-4 text-cyan-400" /> Persisted API Request Logs (Latest 30)
          </h2>
          <span className="text-[10px] font-mono text-slate-400">
            Uptime: {Math.round(ops?.traffic?.uptime_seconds || 0)}s · Total reqs: {ops?.traffic?.total_requests || 0}
          </span>
        </div>
        <div className="overflow-x-auto max-h-[260px] overflow-y-auto">
          <table className="w-full text-[11px] font-mono text-left">
            <thead className="text-[10px] uppercase text-slate-400 border-b border-cyan-500/15 sticky top-0 bg-[#07162a]">
              <tr>
                <th className="py-2 pr-3">Time</th>
                <th className="py-2 pr-3">Method</th>
                <th className="py-2 pr-3">Endpoint</th>
                <th className="py-2 pr-3">Status</th>
                <th className="py-2">Latency</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-cyan-500/10">
              {logs.map((l) => (
                <tr key={l.id} className="hover:bg-cyan-500/5">
                  <td className="py-1.5 pr-3 text-slate-400">{l.timestamp.slice(11, 19)}Z</td>
                  <td className="py-1.5 pr-3 text-cyan-300 font-bold">{l.method}</td>
                  <td className="py-1.5 pr-3 text-slate-200">{l.path}</td>
                  <td className="py-1.5 pr-3">
                    <span className={l.status_code >= 400 ? 'text-rose-400 font-bold' : 'text-emerald-300'}>
                      {l.status_code}
                    </span>
                  </td>
                  <td className="py-1.5 text-slate-300">{l.latency_ms} ms</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </GlassCard>
    </div>
  )
}
