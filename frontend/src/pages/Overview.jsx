import React from 'react'
import { useNavigate } from 'react-router-dom'
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
} from 'recharts'
import {
  Zap,
  Wind,
  Droplets,
  ShieldAlert,
  ArrowRight,
  Leaf,
  CheckCircle2,
  Database,
  Cpu,
  Bot,
  Wrench,
} from 'lucide-react'
import { GlassCard } from '../components/GlassCard'
import { MetricGauge } from '../components/MetricGauge'
import { StatusBadge } from '../components/StatusBadge'
import { CampusTwinMap } from '../components/CampusTwinMap'
import { LoadingState, ErrorState } from '../components/States'

export default function Overview({ data, loading, error, onRetry }) {
  const navigate = useNavigate()

  if (loading && !data) return <LoadingState label="Initializing Campus Digital Twin…" />
  if (error && !data) return <ErrorState message={error} onRetry={onRetry} />
  if (!data) return null

  const { energy, air_quality: aq, water_flow: water, buildings, alerts, workflow_counts: wf } = data
  const topAlert = alerts?.[0]
  const trend = (energy?.daily_trend || []).slice(-7)

  const loopSteps = [
    { step: '01', label: 'Ingest', value: `${wf?.total_readings?.toLocaleString() || 0} rows`, icon: Database, to: '/utilities' },
    { step: '02', label: 'Predict', value: 'RF 24h Forecast', icon: Cpu, to: '/analytics' },
    { step: '03', label: 'Detect', value: `${wf?.open_anomalies || 0} Active`, icon: ShieldAlert, to: '/investigation' },
    { step: '04', label: 'Investigate', value: 'Evidence + Agent', icon: Bot, to: '/investigation' },
    { step: '05', label: 'Resolve', value: `${wf?.resolved_tickets || 0} Verified`, icon: Wrench, to: '/maintenance' },
  ]

  return (
    <div className="space-y-4 pb-6">
      {/* Main Hero Digital Twin Stage with Floating Glassmorphic HUD Cards */}
      <div className="relative rounded-2xl border border-cyan-500/20 bg-[#020a18]/70 overflow-hidden p-3 lg:p-4">
        <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 items-center">
          {/* LEFT FLOATING HUD COLUMN */}
          <div className="xl:col-span-3 flex flex-col gap-4 z-10 order-2 xl:order-1">
            {/* ENERGY Card — echoes reference top-left panel */}
            <GlassCard strong className="p-4">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <p className="text-[11px] font-bold tracking-[0.14em] uppercase text-cyan-200 flex items-center gap-1.5">
                    <Zap className="w-3.5 h-3.5 text-emerald-400" />
                    ENERGY:{' '}
                    <span className="text-emerald-300 font-mono">
                      {energy?.efficiency_vs_static_baseline_pct ?? 32}% Saved*
                    </span>
                  </p>
                  <p className="text-[10px] text-slate-400 mt-0.5">
                    {Math.round(energy?.total_actual_kwh || 0).toLocaleString()} kWh (7d) vs static ref
                  </p>
                </div>
                <div className="w-10 h-10 shrink-0 rounded-full border-2 border-cyan-400/50 bg-emerald-500/10 flex items-center justify-center shadow-[0_0_16px_rgba(16,240,160,0.3)]">
                  <Leaf className="w-4 h-4 text-emerald-300" />
                </div>
              </div>
              <div className="h-[118px] mt-3 -mx-1">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={trend} margin={{ top: 6, right: 20, left: 16, bottom: 0 }}>
                    <defs>
                      <linearGradient id="energyCyanGrad" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#22d3ee" stopOpacity={0.5} />
                        <stop offset="95%" stopColor="#22d3ee" stopOpacity={0} />
                      </linearGradient>
                    </defs>
                    <XAxis dataKey="label" tick={{ fill: '#94a3b8', fontSize: 9 }} tickLine={false} axisLine={false} interval={1} />
                    <YAxis hide domain={['dataMin - 200', 'dataMax + 200']} />
                    <Tooltip
                      contentStyle={{ background: '#041225', border: '1px solid rgba(34,211,238,0.4)', borderRadius: 8, fontSize: 11 }}
                      formatter={(v) => [`${Math.round(v).toLocaleString()} kWh`, 'Actual']}
                    />
                    <Area type="monotone" dataKey="actual_kwh" stroke="#38bdf8" strokeWidth={2.2} fill="url(#energyCyanGrad)" />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
              <p className="text-[9px] text-slate-500 mt-1">*Illustrative vs unscheduled static baseline (synthetic)</p>
            </GlassCard>

            {/* WATER FLOW Card — echoes reference bottom-left panel */}
            <GlassCard className="p-4">
              <div className="flex items-center justify-between mb-2">
                <p className="text-[11px] font-bold tracking-[0.14em] uppercase text-cyan-200 flex items-center gap-1.5">
                  <Droplets className="w-3.5 h-3.5 text-cyan-400" />
                  WATER FLOW (L/s)
                </p>
                <StatusBadge value="synthetic" label="Simulated" />
              </div>
              <div className="flex items-center gap-3">
                <MetricGauge value={water?.main_lps ?? 150} max={220} label="Flow" subLabel="L/s" size={102} />
                <div className="flex-1 space-y-1.5 text-xs font-mono">
                  <div className="flex justify-between items-center border-b border-cyan-500/15 pb-1">
                    <span className="text-slate-400 font-sans">Main</span>
                    <span className="text-cyan-200 font-semibold">{water?.main_lps} L/s</span>
                  </div>
                  <div className="flex justify-between items-center border-b border-cyan-500/15 pb-1">
                    <span className="text-slate-400 font-sans">Greywater</span>
                    <span className="text-emerald-300 font-semibold">{water?.greywater_lps} L/s</span>
                  </div>
                  <div className="flex justify-between items-center">
                    <span className="text-slate-400 font-sans">Cooling Loop</span>
                    <span className="text-sky-300 font-semibold">{water?.cooling_loop_lps} L/s</span>
                  </div>
                </div>
              </div>
            </GlassCard>
          </div>

          {/* CENTER INTERACTIVE 3D ISOMETRIC DIGITAL TWIN */}
          <div className="xl:col-span-6 order-1 xl:order-2 flex flex-col items-center">
            <CampusTwinMap
              buildings={buildings || []}
              onSelect={(b) => navigate(`/buildings?selected=${b.id}`)}
            />
            <p className="relative z-20 text-[10px] text-cyan-300/75 tracking-[0.16em] uppercase font-mono mt-2">
              Click any pulsing building node to inspect telemetry, forecast & anomalies
            </p>
          </div>

          {/* RIGHT FLOATING HUD COLUMN */}
          <div className="xl:col-span-3 flex flex-col gap-4 z-10 order-3">
            {/* AIR QUALITY SENSORS Card — echoes reference top-right panel */}
            <GlassCard strong className="p-4">
              <div className="flex items-center justify-between mb-3">
                <p className="text-[11px] font-bold tracking-[0.14em] uppercase text-cyan-200 flex items-center gap-1.5">
                  <Wind className="w-3.5 h-3.5 text-cyan-400" />
                  AIR QUALITY
                </p>
                <StatusBadge value="synthetic" label="Simulated" />
              </div>
              <div className="flex items-center gap-3.5">
                <div className="w-14 h-14 shrink-0 rounded-full border border-cyan-400/40 bg-cyan-500/10 flex flex-col items-center justify-center shadow-[0_0_20px_rgba(34,211,238,0.2)]">
                  <span className="text-lg font-bold font-mono text-white leading-none">{aq?.aqi ?? 42}</span>
                  <span className="text-[9px] text-emerald-300 uppercase mt-0.5">{aq?.rating || 'Good'}</span>
                </div>
                <ul className="flex-1 space-y-1.5 text-xs">
                  <li className="flex items-center justify-between">
                    <span className="text-slate-400">AQI</span>
                    <span className="font-mono text-emerald-300 font-semibold">{aq?.aqi} ({aq?.rating})</span>
                  </li>
                  <li className="flex items-center justify-between">
                    <span className="text-slate-400">CO₂</span>
                    <span className="font-mono text-cyan-200 font-semibold">{aq?.co2_ppm} ppm</span>
                  </li>
                  <li className="flex items-center justify-between">
                    <span className="text-slate-400">PM2.5</span>
                    <span className="font-mono text-sky-200 font-semibold">{aq?.pm25_ug_m3} µg/m³</span>
                  </li>
                </ul>
              </div>
            </GlassCard>

            {/* ACTIVE ANOMALY SPOTLIGHT Card */}
            <GlassCard className="p-4 border-rose-500/30">
              <div className="flex items-center justify-between mb-2">
                <p className="text-[11px] font-bold tracking-[0.14em] uppercase text-rose-300 flex items-center gap-1.5">
                  <ShieldAlert className="w-3.5 h-3.5" />
                  ACTIVE ANOMALY
                </p>
                {topAlert && <StatusBadge value={topAlert.severity} />}
              </div>
              {topAlert ? (
                <div className="space-y-2.5">
                  <div>
                    <p className="text-sm font-bold text-white">{topAlert.building_name}</p>
                    <p className="text-[11px] text-slate-300 capitalize">
                      {topAlert.anomaly_type.replace(/_/g, ' ')}
                    </p>
                  </div>
                  <div className="grid grid-cols-3 gap-1.5 text-center rounded-lg bg-[#030d1d]/80 p-2 border border-cyan-500/15 font-mono">
                    <div>
                      <p className="text-[9px] text-slate-400 font-sans">Actual</p>
                      <p className="text-xs font-bold text-rose-300">{topAlert.actual_kwh.toFixed(0)}</p>
                    </div>
                    <div>
                      <p className="text-[9px] text-slate-400 font-sans">Expect</p>
                      <p className="text-xs font-bold text-emerald-300">{topAlert.expected_kwh.toFixed(0)}</p>
                    </div>
                    <div>
                      <p className="text-[9px] text-slate-400 font-sans">Delta</p>
                      <p className="text-xs font-bold text-amber-300">+{topAlert.deviation_percentage.toFixed(0)}%</p>
                    </div>
                  </div>
                  <button
                    onClick={() => navigate(`/investigation?anomaly=${topAlert.id}`)}
                    className="w-full flex items-center justify-center gap-1.5 py-2 px-3 rounded-lg bg-gradient-to-r from-cyan-500/25 to-emerald-500/20 hover:from-cyan-500/35 hover:to-emerald-500/30 border border-cyan-400/45 text-xs font-semibold text-white transition-all"
                  >
                    Investigate with AI Agent <ArrowRight className="w-3.5 h-3.5" />
                  </button>
                </div>
              ) : (
                <div className="flex items-center gap-2 text-emerald-300 text-xs py-2">
                  <CheckCircle2 className="w-4 h-4" /> All buildings within expected baseline
                </div>
              )}
            </GlassCard>
          </div>
        </div>
      </div>

      {/* Connected Operational Loop Strip (Core CampusMind AI Differentiator) */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
        {loopSteps.map(({ step, label, value, icon: Icon, to }) => (
          <GlassCard key={step} onClick={() => navigate(to)} className="p-3.5 flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg bg-cyan-500/12 border border-cyan-400/30 flex items-center justify-center text-cyan-300 shrink-0">
              <Icon className="w-4 h-4" />
            </div>
            <div className="min-w-0">
              <p className="text-[10px] font-mono text-cyan-400/80 uppercase tracking-wider">
                {step} · {label}
              </p>
              <p className="text-xs font-semibold text-white truncate mt-0.5">{value}</p>
            </div>
          </GlassCard>
        ))}
      </div>

      {/* Compact Campus Buildings Strip */}
      <GlassCard className="p-4">
        <div className="flex items-center justify-between mb-3">
          <h2 className="text-xs font-bold uppercase tracking-[0.14em] text-cyan-200">
            5 Monitored Campus Buildings
          </h2>
          <button
            onClick={() => navigate('/buildings')}
            className="text-[11px] text-cyan-300 hover:text-cyan-100 flex items-center gap-1"
          >
            View Details <ArrowRight className="w-3 h-3" />
          </button>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
          {(buildings || []).map((b) => (
            <div
              key={b.id}
              onClick={() => navigate(`/buildings?selected=${b.id}`)}
              className="p-3 rounded-xl bg-[#041022]/75 border border-cyan-500/15 hover:border-cyan-400/45 cursor-pointer transition-all"
            >
              <div className="flex items-center justify-between gap-1.5">
                <p className="text-[11px] font-bold text-white whitespace-nowrap">{b.name}</p>
                <StatusBadge value={b.status} className="text-[9px] px-1.5 py-0" />
              </div>
              <p className="text-[10px] text-slate-400 capitalize mt-0.5">{b.building_type} · {b.capacity_people} cap</p>
              <div className="mt-2.5 flex items-baseline justify-between font-mono">
                <span className="text-base font-bold text-cyan-200">{b.latest_kwh?.toFixed(0) ?? '—'}</span>
                <span className="text-[10px] text-slate-400">kWh (exp {b.expected_kwh?.toFixed(0) ?? '—'})</span>
              </div>
            </div>
          ))}
        </div>
      </GlassCard>
    </div>
  )
}
