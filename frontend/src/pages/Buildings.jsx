import React, { useEffect, useState } from 'react'
import { useSearchParams, useNavigate } from 'react-router-dom'
import {
  ResponsiveContainer,
  ComposedChart,
  Area,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend,
} from 'recharts'
import { Building2, Thermometer, Users, Clock, ShieldAlert, Wrench, Wind } from 'lucide-react'
import { api } from '../services/api'
import { GlassCard } from '../components/GlassCard'
import { StatusBadge } from '../components/StatusBadge'
import { LoadingState, ErrorState } from '../components/States'

export default function Buildings() {
  const [params, setParams] = useSearchParams()
  const navigate = useNavigate()
  const [buildings, setBuildings] = useState([])
  const [selectedId, setSelectedId] = useState(Number(params.get('selected')) || 2)
  const [detail, setDetail] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    api
      .getBuildings()
      .then((res) => {
        setBuildings(res.items || [])
        const fromUrl = Number(params.get('selected'))
        if (fromUrl) setSelectedId(fromUrl)
        else if (res.items?.length) setSelectedId(2)
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false))
  }, [])

  useEffect(() => {
    if (!selectedId) return
    setParams({ selected: String(selectedId) }, { replace: true })
    api
      .getBuildingDetail(selectedId)
      .then(setDetail)
      .catch((err) => setError(err.message))
  }, [selectedId])

  if (loading) return <LoadingState label="Loading building telemetry…" />
  if (error && !buildings.length) return <ErrorState message={error} />

  // Combine last 24h actual readings + next 24h forecast into one timeline
  const chartData = [
    ...(detail?.readings || []).slice(-24).map((r) => ({
      label: r.timestamp.slice(5, 16).replace('T', ' '),
      actual: r.consumption_kwh,
      forecast: null,
      upper: null,
      lower: null,
    })),
    ...(detail?.forecast || []).slice(0, 24).map((f) => ({
      label: f.timestamp.slice(5, 16).replace('T', ' '),
      actual: null,
      forecast: f.predicted_kwh,
      upper: f.upper_bound_kwh,
      lower: f.lower_bound_kwh,
    })),
  ]

  const bInfo = detail?.building

  return (
    <div className="space-y-4 pb-6">
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
        {buildings.map((b) => {
          const isSel = b.id === selectedId
          return (
            <GlassCard
              key={b.id}
              strong={isSel}
              onClick={() => setSelectedId(b.id)}
              className={`p-3.5 transition-all ${isSel ? 'ring-1 ring-cyan-400/60' : ''}`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-[10px] font-mono text-cyan-400/80">{b.code}</span>
                <StatusBadge value={b.status} />
              </div>
              <h3 className="text-sm font-bold text-white mt-1.5">{b.name}</h3>
              <p className="text-[11px] text-slate-400 capitalize">{b.building_type}</p>
              <div className="mt-3 flex items-baseline justify-between font-mono text-xs">
                <span className="text-base font-bold text-cyan-200">{b.latest_kwh?.toFixed(1) ?? '—'}</span>
                <span className="text-slate-400">kWh</span>
              </div>
              <div className="mt-1 flex items-center justify-between text-[10px] text-slate-400">
                <span>{b.open_anomalies} {b.open_anomalies === 1 ? 'anomaly' : 'anomalies'}</span>
                <span>{b.open_tickets} {b.open_tickets === 1 ? 'ticket' : 'tickets'}</span>
              </div>
            </GlassCard>
          )
        })}
      </div>

      {bInfo && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          {/* Chart */}
          <GlassCard strong className="lg:col-span-8 p-5">
            <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
              <div>
                <h2 className="text-base font-bold text-white flex items-center gap-2">
                  <Building2 className="w-4 h-4 text-cyan-400" />
                  {bInfo.name} — Actual (24h) & ML Forecast (Next 24h)
                </h2>
                <p className="text-xs text-slate-400 mt-0.5">{bInfo.chiller_zone} · Synthetic hourly kWh telemetry</p>
              </div>
              <StatusBadge value="synthetic" label="RandomForest Forecast" />
            </div>

            <div className="h-[310px]">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={chartData} margin={{ top: 10, right: 12, left: 6, bottom: 0 }}>
                  <CartesianGrid stroke="rgba(56,189,248,0.08)" strokeDasharray="3 3" />
                  <XAxis dataKey="label" tick={{ fill: '#94a3b8', fontSize: 10 }} interval={5} />
                  <YAxis tick={{ fill: '#94a3b8', fontSize: 10 }} unit=" kWh" width={68} />
                  <Tooltip
                    contentStyle={{ background: '#041225', border: '1px solid rgba(34,211,238,0.35)', borderRadius: 10, fontSize: 11 }}
                  />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  <Area
                    type="monotone"
                    dataKey="actual"
                    name="Actual kWh"
                    stroke="#22d3ee"
                    strokeWidth={2.2}
                    fill="rgba(34,211,238,0.16)"
                    connectNulls={false}
                  />
                  <Line
                    type="monotone"
                    dataKey="forecast"
                    name="Forecast kWh"
                    stroke="#10f0a0"
                    strokeWidth={2.2}
                    strokeDasharray="5 4"
                    dot={false}
                    connectNulls={false}
                  />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          </GlassCard>

          {/* Building specs & simulated indoor air */}
          <div className="lg:col-span-4 space-y-4">
            <GlassCard className="p-4 space-y-3">
              <h3 className="text-xs font-bold uppercase tracking-[0.14em] text-cyan-200">Facility Profile</h3>
              <div className="grid grid-cols-2 gap-3 text-xs">
                <div className="p-2.5 rounded-lg bg-[#041022]/80 border border-cyan-500/15">
                  <p className="text-slate-400 flex items-center gap-1"><Users className="w-3 h-3" /> Capacity</p>
                  <p className="font-mono font-bold text-white mt-0.5">{bInfo.capacity_people}</p>
                </div>
                <div className="p-2.5 rounded-lg bg-[#041022]/80 border border-cyan-500/15">
                  <p className="text-slate-400 flex items-center gap-1"><Clock className="w-3 h-3" /> Schedule</p>
                  <p className="font-mono font-bold text-white mt-0.5">
                    {String(bInfo.weekday_start_hour).padStart(2, '0')}:00–{String(bInfo.weekday_end_hour).padStart(2, '0')}:00
                  </p>
                </div>
                <div className="p-2.5 rounded-lg bg-[#041022]/80 border border-cyan-500/15">
                  <p className="text-slate-400">Idle Baseline</p>
                  <p className="font-mono font-bold text-cyan-200 mt-0.5">{bInfo.base_kwh_idle} kWh</p>
                </div>
                <div className="p-2.5 rounded-lg bg-[#041022]/80 border border-cyan-500/15">
                  <p className="text-slate-400">Peak Baseline</p>
                  <p className="font-mono font-bold text-emerald-300 mt-0.5">{bInfo.base_kwh_active} kWh</p>
                </div>
              </div>
              <div className="pt-2 border-t border-cyan-500/15 text-xs flex items-center justify-between">
                <span className="text-slate-400 flex items-center gap-1.5"><Wind className="w-3.5 h-3.5 text-cyan-400" /> Air Quality (Sim)</span>
                <span className="font-mono text-emerald-300">
                  AQI {detail.air_quality.aqi} · {detail.air_quality.co2_ppm} ppm CO₂
                </span>
              </div>
              <div className="text-xs flex items-center justify-between">
                <span className="text-slate-400 flex items-center gap-1.5"><Thermometer className="w-3.5 h-3.5 text-cyan-400" /> Area</span>
                <span className="font-mono text-slate-200">{bInfo.area_sqm.toLocaleString()} m²</span>
              </div>
            </GlassCard>

            <GlassCard className="p-4">
              <div className="flex items-center justify-between mb-2">
                <h3 className="text-xs font-bold uppercase tracking-[0.14em] text-cyan-200 flex items-center gap-1.5">
                  <ShieldAlert className="w-3.5 h-3.5 text-rose-400" /> Recent Anomalies
                </h3>
                <button
                  onClick={() => navigate('/investigation')}
                  className="text-[10px] text-cyan-300 hover:underline"
                >
                  Open Center
                </button>
              </div>
              {detail.anomalies?.length ? (
                <div className="space-y-2 max-h-[160px] overflow-y-auto pr-1">
                  {detail.anomalies.map((a) => (
                    <button
                      key={a.id}
                      onClick={() => navigate(`/investigation?anomaly=${a.id}`)}
                      className="w-full text-left p-2.5 rounded-lg bg-[#041022]/80 border border-cyan-500/15 hover:border-cyan-400/45 transition-colors"
                    >
                      <div className="flex items-center justify-between">
                        <span className="text-[11px] font-semibold text-white capitalize">{a.anomaly_type.replace(/_/g, ' ')}</span>
                        <StatusBadge value={a.severity} />
                      </div>
                      <p className="text-[10px] font-mono text-slate-400 mt-1">
                        {a.actual_kwh} vs {a.expected_kwh} kWh (+{a.deviation_percentage}%) · {a.timestamp.slice(0, 16).replace('T', ' ')}
                      </p>
                    </button>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-slate-400 py-3">No anomalies logged for this building.</p>
              )}

              <div className="mt-3 pt-3 border-t border-cyan-500/15">
                <h4 className="text-[11px] font-bold text-slate-300 flex items-center gap-1.5 mb-2">
                  <Wrench className="w-3.5 h-3.5 text-amber-300" /> Tickets ({detail.tickets?.length || 0})
                </h4>
                {detail.tickets?.map((t) => (
                  <div key={t.id} className="flex items-center justify-between gap-2 text-[11px] py-1">
                    <span className="truncate text-slate-300">{t.ticket_code}: {t.title}</span>
                    <StatusBadge value={t.status} />
                  </div>
                ))}
              </div>
            </GlassCard>
          </div>
        </div>
      )}
    </div>
  )
}
