import React, { useEffect, useState } from 'react'
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend,
} from 'recharts'
import { Upload, Cpu, Download, CheckCircle2, AlertTriangle, Snowflake, FileSpreadsheet } from 'lucide-react'
import { api } from '../services/api'
import { GlassCard } from '../components/GlassCard'
import { StatusBadge } from '../components/StatusBadge'
import { LoadingState } from '../components/States'

const CLEAN_SAMPLE_CSV = `building_id,building_name,timestamp,consumption_kwh,temperature_c,occupancy_est,source
2,CS Block,2026-12-16T19:00:00Z,134.8,24.1,240,synthetic_demo_csv
2,CS Block,2026-12-16T20:00:00Z,192.0,23.4,95,synthetic_demo_csv
2,CS Block,2026-12-16T21:30:00Z,240.0,22.8,42,synthetic_demo_csv
1,Academic Block,2026-12-16T21:00:00Z,74.2,22.8,20,synthetic_demo_csv
4,Library,2026-12-16T21:00:00Z,112.4,22.8,340,synthetic_demo_csv`

const MALFORMED_SAMPLE_CSV = `building_id,timestamp,consumption_kwh,temperature_c
2,2026-12-16T21:30:00Z,-45.2,22.8
99,invalid-date,180.0,23.1
4,2026-12-16T22:00:00Z,not-a-number,22.5`

function downloadText(filename, content) {
  const blob = new Blob([content], { type: 'text/csv;charset=utf-8;' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  URL.revokeObjectURL(url)
}

export default function Utilities() {
  const [summary, setSummary] = useState(null)
  const [uploads, setUploads] = useState([])
  const [chillers, setChillers] = useState([])
  const [uploading, setUploading] = useState(false)
  const [uploadResult, setUploadResult] = useState(null)
  const [uploadError, setUploadError] = useState('')
  const [predBusy, setPredBusy] = useState(false)
  const [predMsg, setPredMsg] = useState('')
  const [loading, setLoading] = useState(true)

  const refresh = () => {
    Promise.all([api.getEnergySummary(7), api.getUploads(), api.getOverview()])
      .then(([s, u, o]) => {
        setSummary(s)
        setUploads(u.items || [])
        setChillers(o.chillers || [])
      })
      .finally(() => setLoading(false))
  }

  useEffect(() => {
    refresh()
  }, [])

  const handleFile = async (file) => {
    if (!file) return
    setUploading(true)
    setUploadResult(null)
    setUploadError('')
    try {
      const res = await api.uploadEnergyCsv(file)
      setUploadResult(res)
      refresh()
    } catch (err) {
      setUploadError(err.message)
      refresh()
    } finally {
      setUploading(false)
    }
  }

  const handleRunForecast = async () => {
    setPredBusy(true)
    setPredMsg('')
    try {
      const res = await api.runPredictions({ horizonHours: 24 })
      setPredMsg(`Generated ${res.predictions_generated} hourly predictions across all 5 buildings (${res.model_name}).`)
    } catch (err) {
      setPredMsg(`Error: ${err.message}`)
    } finally {
      setPredBusy(false)
    }
  }

  if (loading) return <LoadingState label="Loading utilities & ingestion console…" />

  return (
    <div className="space-y-4 pb-6">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        {/* CSV Upload & Ingestion */}
        <GlassCard strong className="lg:col-span-5 p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold uppercase tracking-[0.12em] text-cyan-200 flex items-center gap-2">
              <FileSpreadsheet className="w-4 h-4 text-cyan-400" />
              CSV Meter Data Ingestion
            </h2>
            <StatusBadge value="synthetic" label="Validated" />
          </div>

          <label className="block border-2 border-dashed border-cyan-500/35 hover:border-cyan-400/70 rounded-xl p-6 text-center cursor-pointer bg-[#041022]/60 transition-colors">
            <Upload className="w-8 h-8 text-cyan-400 mx-auto mb-2" />
            <p className="text-sm font-semibold text-white">
              {uploading ? 'Validating & ingesting CSV…' : 'Drop CSV or click to upload'}
            </p>
            <p className="text-[11px] text-slate-400 mt-1">
              Required columns: <code className="text-cyan-300">building_id, timestamp, consumption_kwh</code>
            </p>
            <input
              type="file"
              accept=".csv"
              className="hidden"
              disabled={uploading}
              onChange={(e) => handleFile(e.target.files?.[0])}
            />
          </label>

          <div className="flex flex-wrap gap-2">
            <button
              onClick={() => downloadText('campus_demo_upload.csv', CLEAN_SAMPLE_CSV)}
              className="flex-1 flex items-center justify-center gap-1.5 py-2 px-3 rounded-lg bg-cyan-500/12 hover:bg-cyan-500/22 border border-cyan-400/30 text-[11px] font-semibold text-cyan-200"
            >
              <Download className="w-3.5 h-3.5" /> Sample Clean CSV
            </button>
            <button
              onClick={() => downloadText('campus_malformed_test.csv', MALFORMED_SAMPLE_CSV)}
              className="flex-1 flex items-center justify-center gap-1.5 py-2 px-3 rounded-lg bg-amber-500/10 hover:bg-amber-500/20 border border-amber-400/30 text-[11px] font-semibold text-amber-200"
            >
              <AlertTriangle className="w-3.5 h-3.5" /> Malformed Test CSV
            </button>
          </div>

          {uploadResult && (
            <div className="p-3 rounded-lg bg-[#041225] border border-cyan-500/30 text-xs space-y-1.5">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-white flex items-center gap-1.5">
                  <CheckCircle2 className="w-4 h-4 text-emerald-400" /> {uploadResult.filename}
                </span>
                <StatusBadge value={uploadResult.status} />
              </div>
              <p className="font-mono text-[11px] text-slate-300">
                Received {uploadResult.rows_received} · Inserted {uploadResult.rows_inserted} · Updated {uploadResult.rows_updated} · Rejected {uploadResult.rows_rejected} ({uploadResult.duration_ms} ms)
              </p>
              {uploadResult.error_samples?.length > 0 && (
                <ul className="text-[10px] font-mono text-rose-300 list-disc list-inside space-y-0.5 pt-1">
                  {uploadResult.error_samples.map((e, i) => (
                    <li key={i}>Row {e.row}: {e.error}</li>
                  ))}
                </ul>
              )}
            </div>
          )}

          {uploadError && (
            <div className="p-3 rounded-lg bg-rose-500/15 border border-rose-500/35 text-xs text-rose-200">
              {uploadError}
            </div>
          )}

          <div className="pt-3 border-t border-cyan-500/15">
            <button
              onClick={handleRunForecast}
              disabled={predBusy}
              className="w-full flex items-center justify-center gap-2 py-2.5 px-4 rounded-lg bg-gradient-to-r from-cyan-500/25 to-emerald-500/20 hover:from-cyan-500/35 hover:to-emerald-500/30 border border-cyan-400/45 text-xs font-bold text-white transition-all"
            >
              <Cpu className="w-4 h-4" />
              {predBusy ? 'Running RandomForest Forecasts…' : 'Run 24h ML Forecast (All 5 Buildings)'}
            </button>
            {predMsg && <p className="text-[11px] text-emerald-300 mt-2 font-mono">{predMsg}</p>}
          </div>
        </GlassCard>

        {/* Per-Building Energy Comparison Chart */}
        <GlassCard className="lg:col-span-7 p-5">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
            <div>
              <h2 className="text-sm font-bold uppercase tracking-[0.12em] text-cyan-200">
                7-Day Actual vs Contextual Expected (kWh)
              </h2>
              <p className="text-xs text-slate-400 mt-0.5">Comparing each campus building against its schedule-aware baseline</p>
            </div>
          </div>
          <div className="h-[300px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={summary?.by_building || []}>
                <CartesianGrid stroke="rgba(56,189,248,0.08)" strokeDasharray="3 3" />
                <XAxis dataKey="building_name" tick={{ fill: '#cbd5e1', fontSize: 10 }} />
                <YAxis tick={{ fill: '#94a3b8', fontSize: 10 }} />
                <Tooltip
                  contentStyle={{ background: '#041225', border: '1px solid rgba(34,211,238,0.35)', borderRadius: 10, fontSize: 11 }}
                />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="actual_kwh" name="Actual kWh" fill="#22d3ee" radius={[6, 6, 0, 0]} />
                <Bar dataKey="expected_kwh" name="Expected kWh" fill="#10b981" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>
      </div>

      {/* Chiller Plant Status (ties into "Chiller 3 Maintenance Due" ticker!) */}
      <GlassCard className="p-5">
        <div className="flex items-center justify-between mb-3">
          <h2 className="text-sm font-bold uppercase tracking-[0.12em] text-cyan-200 flex items-center gap-2">
            <Snowflake className="w-4 h-4 text-cyan-400" /> Chiller Plant & HVAC Loops
          </h2>
          <StatusBadge value="synthetic" label="Simulated Status" />
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3">
          {chillers.map((ch) => (
            <div key={ch.id} className="p-3.5 rounded-xl bg-[#041022]/80 border border-cyan-500/15 space-y-2">
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-mono text-cyan-300 font-bold">{ch.id}</span>
                <StatusBadge value={ch.status} />
              </div>
              <p className="text-xs font-bold text-white">{ch.name}</p>
              <div className="flex justify-between text-[11px] font-mono text-slate-300">
                <span>COP {ch.cop}</span>
                <span>Load {ch.load_pct}%</span>
              </div>
              <div className="w-full h-1.5 rounded-full bg-slate-800 overflow-hidden">
                <div
                  className={`h-full rounded-full ${ch.load_pct > 82 ? 'bg-amber-400' : 'bg-cyan-400'}`}
                  style={{ width: `${ch.load_pct}%` }}
                />
              </div>
              <p className="text-[10px] text-slate-400">{ch.note}</p>
            </div>
          ))}
        </div>
      </GlassCard>

      {/* Ingestion Audit History */}
      <GlassCard className="p-5">
        <h2 className="text-sm font-bold uppercase tracking-[0.12em] text-cyan-200 mb-3">
          Recent CSV Ingestion Audit Runs
        </h2>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="text-[10px] uppercase tracking-wider text-slate-400 border-b border-cyan-500/15">
              <tr>
                <th className="py-2 pr-4">File</th>
                <th className="py-2 pr-4">Status</th>
                <th className="py-2 pr-4">Received</th>
                <th className="py-2 pr-4">Inserted / Updated</th>
                <th className="py-2 pr-4">Rejected</th>
                <th className="py-2 pr-4">Duration</th>
                <th className="py-2">Timestamp</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-cyan-500/10 font-mono">
              {uploads.map((u) => (
                <tr key={u.id} className="hover:bg-cyan-500/5">
                  <td className="py-2.5 pr-4 font-sans text-white">{u.filename}</td>
                  <td className="py-2.5 pr-4"><StatusBadge value={u.status} /></td>
                  <td className="py-2.5 pr-4 text-slate-300">{u.rows_received}</td>
                  <td className="py-2.5 pr-4 text-emerald-300">{u.rows_inserted} / {u.rows_updated}</td>
                  <td className="py-2.5 pr-4 text-rose-300">{u.rows_rejected}</td>
                  <td className="py-2.5 pr-4 text-slate-300">{u.duration_ms} ms</td>
                  <td className="py-2.5 text-slate-400">{u.created_at.slice(0, 19).replace('T', ' ')}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </GlassCard>
    </div>
  )
}
