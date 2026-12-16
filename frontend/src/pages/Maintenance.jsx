import React, { useEffect, useState } from 'react'
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  ReferenceLine,
} from 'recharts'
import { Wrench, Plus, CheckCircle2, AlertTriangle, TrendingDown, X } from 'lucide-react'
import { api } from '../services/api'
import { GlassCard } from '../components/GlassCard'
import { StatusBadge } from '../components/StatusBadge'
import { LoadingState, EmptyState } from '../components/States'

export default function Maintenance() {
  const [tickets, setTickets] = useState([])
  const [buildings, setBuildings] = useState([])
  const [statusFilter, setStatusFilter] = useState('all')
  const [selectedId, setSelectedId] = useState(null)
  const [verification, setVerification] = useState(null)
  const [notes, setNotes] = useState('')
  const [showCreate, setShowCreate] = useState(false)
  const [form, setForm] = useState({ building_id: 2, title: '', priority: 'high', assigned_team: 'Electrical & HVAC Ops', description: '' })
  const [toast, setToast] = useState(null)
  const [loading, setLoading] = useState(true)

  const load = async (preferId = null) => {
    const [tRes, bRes] = await Promise.all([
      api.getTickets({ status: statusFilter }),
      api.getBuildings(),
    ])
    const items = tRes.items || []
    setTickets(items)
    setBuildings(bRes.items || [])
    const target = preferId || selectedId || items[0]?.id || null
    setSelectedId(target)
    setLoading(false)
  }

  useEffect(() => {
    load()
  }, [statusFilter])

  useEffect(() => {
    if (!selectedId) return
    const t = tickets.find((x) => x.id === selectedId)
    setNotes(t?.resolution_notes || '')
    api.getTicketVerification(selectedId).then(setVerification).catch(() => setVerification(null))
  }, [selectedId, tickets.length])

  const notify = (type, message) => {
    setToast({ type, message })
    setTimeout(() => setToast(null), 4500)
  }

  const handleTransition = async (ticketId, nextStatus) => {
    try {
      await api.updateTicket(ticketId, {
        status: nextStatus,
        resolution_notes: notes || undefined,
      })
      notify('ok', `Ticket updated to "${nextStatus.replace(/_/g, ' ')}".`)
      await load(ticketId)
      const v = await api.getTicketVerification(ticketId)
      setVerification(v)
    } catch (err) {
      notify('err', err.message)
    }
  }

  const handleCreate = async (e) => {
    e.preventDefault()
    if (!form.title.trim()) return
    try {
      const created = await api.createTicket({ ...form, building_id: Number(form.building_id) })
      notify('ok', `Ticket ${created.ticket_code} created.`)
      setShowCreate(false)
      setForm({ building_id: 2, title: '', priority: 'high', assigned_team: 'Electrical & HVAC Ops', description: '' })
      await load(created.id)
    } catch (err) {
      notify('err', err.message)
    }
  }

  if (loading) return <LoadingState label="Loading maintenance tickets…" />

  const selected = tickets.find((t) => t.id === selectedId)

  return (
    <div className="space-y-4 pb-6">
      {toast && (
        <div
          className={`px-4 py-2.5 rounded-xl border text-xs font-medium flex items-center gap-2 ${
            toast.type === 'ok'
              ? 'bg-emerald-500/15 border-emerald-400/40 text-emerald-200'
              : 'bg-rose-500/15 border-rose-400/40 text-rose-200'
          }`}
        >
          {toast.type === 'ok' ? <CheckCircle2 className="w-4 h-4" /> : <AlertTriangle className="w-4 h-4" />}
          {toast.message}
        </div>
      )}

      <GlassCard className="p-3.5 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          {['all', 'open', 'in_progress', 'resolved', 'verified'].map((st) => (
            <button
              key={st}
              onClick={() => setStatusFilter(st)}
              className={`px-3 py-1.5 rounded-lg text-[11px] font-semibold uppercase tracking-wider border transition-colors ${
                statusFilter === st
                  ? 'bg-cyan-500/25 border-cyan-400/50 text-white'
                  : 'bg-[#041022]/70 border-cyan-500/15 text-slate-400 hover:text-cyan-200'
              }`}
            >
              {st.replace(/_/g, ' ')}
            </button>
          ))}
        </div>
        <button
          onClick={() => setShowCreate(true)}
          className="flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-emerald-500/20 hover:bg-emerald-500/30 border border-emerald-400/45 text-xs font-bold text-emerald-200"
        >
          <Plus className="w-4 h-4" /> New Ticket
        </button>
      </GlassCard>

      {showCreate && (
        <GlassCard strong className="p-5">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-xs font-bold uppercase tracking-[0.14em] text-cyan-200">Create Maintenance Ticket</h3>
            <button onClick={() => setShowCreate(false)} className="text-slate-400 hover:text-white"><X className="w-4 h-4" /></button>
          </div>
          <form onSubmit={handleCreate} className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
            <input
              required
              placeholder="Ticket title (e.g., Inspect CS Block AHU schedule)"
              value={form.title}
              onChange={(e) => setForm({ ...form, title: e.target.value })}
              className="md:col-span-2 bg-[#041022] border border-cyan-500/30 rounded-lg px-3 py-2 text-white focus:outline-none focus:border-cyan-400"
            />
            <select
              value={form.building_id}
              onChange={(e) => setForm({ ...form, building_id: e.target.value })}
              className="bg-[#041022] border border-cyan-500/30 rounded-lg px-3 py-2 text-white"
            >
              {buildings.map((b) => (
                <option key={b.id} value={b.id}>{b.name}</option>
              ))}
            </select>
            <select
              value={form.priority}
              onChange={(e) => setForm({ ...form, priority: e.target.value })}
              className="bg-[#041022] border border-cyan-500/30 rounded-lg px-3 py-2 text-white"
            >
              <option value="critical">Critical</option>
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
            </select>
            <input
              placeholder="Assigned team"
              value={form.assigned_team}
              onChange={(e) => setForm({ ...form, assigned_team: e.target.value })}
              className="bg-[#041022] border border-cyan-500/30 rounded-lg px-3 py-2 text-white"
            />
            <input
              placeholder="Optional description"
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
              className="bg-[#041022] border border-cyan-500/30 rounded-lg px-3 py-2 text-white"
            />
            <button
              type="submit"
              className="md:col-span-2 py-2 rounded-lg bg-cyan-500/25 hover:bg-cyan-500/35 border border-cyan-400/50 text-xs font-bold text-white"
            >
              Submit Ticket
            </button>
          </form>
        </GlassCard>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        {/* Ticket Queue */}
        <GlassCard className="lg:col-span-5 p-4 space-y-2 max-h-[700px] overflow-y-auto">
          <h2 className="text-xs font-bold uppercase tracking-[0.14em] text-cyan-200 flex items-center gap-1.5 mb-2">
            <Wrench className="w-4 h-4 text-amber-300" /> Work Orders ({tickets.length})
          </h2>
          {tickets.length === 0 ? (
            <EmptyState title="No maintenance tickets" description="Create a ticket from the Investigation Center or click New Ticket." />
          ) : (
            tickets.map((t) => {
              const active = t.id === selectedId
              return (
                <button
                  key={t.id}
                  onClick={() => setSelectedId(t.id)}
                  className={`w-full text-left p-3.5 rounded-xl border transition-all ${
                    active
                      ? 'bg-cyan-500/15 border-cyan-400/60'
                      : 'bg-[#041022]/75 border-cyan-500/15 hover:border-cyan-400/35'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[11px] font-mono text-cyan-300 font-bold">{t.ticket_code}</span>
                    <div className="flex items-center gap-1.5">
                      <StatusBadge value={t.priority} />
                      <StatusBadge value={t.status} />
                    </div>
                  </div>
                  <p className="text-xs font-bold text-white mt-1.5 line-clamp-2">{t.title}</p>
                  <div className="mt-2 flex items-center justify-between text-[10px] text-slate-400">
                    <span>{t.building_name}</span>
                    <span>{t.assigned_team}</span>
                  </div>
                </button>
              )
            })
          )}
        </GlassCard>

        {/* Ticket Detail + Resolution Verification */}
        <div className="lg:col-span-7 space-y-4">
          {!selected ? (
            <GlassCard className="p-8"><EmptyState title="Select a ticket to inspect or update" /></GlassCard>
          ) : (
            <>
              <GlassCard strong className="p-5 space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <span className="text-xs font-mono text-cyan-300">{selected.ticket_code} · {selected.building_name}</span>
                    <h2 className="text-base font-bold text-white mt-0.5">{selected.title}</h2>
                    <p className="text-xs text-slate-300 mt-1">{selected.description || 'No description provided.'}</p>
                  </div>
                  <div className="flex gap-1.5">
                    <StatusBadge value={selected.priority} />
                    <StatusBadge value={selected.status} />
                  </div>
                </div>

                {selected.recommended_action && (
                  <div className="p-3 rounded-lg bg-[#041022]/80 border border-cyan-500/20 text-xs">
                    <p className="text-[10px] uppercase tracking-wider text-cyan-300 font-bold mb-1">Recommended Checks</p>
                    <p className="text-slate-300 whitespace-pre-line">{selected.recommended_action}</p>
                  </div>
                )}

                <div>
                  <label className="text-[10px] uppercase tracking-wider text-slate-400 font-bold">Technician Inspection / Resolution Notes</label>
                  <textarea
                    rows={3}
                    value={notes}
                    onChange={(e) => setNotes(e.target.value)}
                    placeholder="Record inspection findings, setpoint adjustment, or equipment repair details…"
                    className="w-full mt-1 bg-[#041022] border border-cyan-500/25 rounded-lg p-2.5 text-xs text-white focus:outline-none focus:border-cyan-400"
                  />
                </div>

                <div className="flex flex-wrap gap-2">
                  <button
                    onClick={() => handleTransition(selected.id, 'in_progress')}
                    className="px-3 py-1.5 rounded-lg bg-amber-500/20 hover:bg-amber-500/30 border border-amber-400/40 text-xs font-semibold text-amber-200"
                  >
                    Mark In Progress
                  </button>
                  <button
                    onClick={() => handleTransition(selected.id, 'resolved')}
                    className="px-3 py-1.5 rounded-lg bg-emerald-500/20 hover:bg-emerald-500/30 border border-emerald-400/40 text-xs font-semibold text-emerald-200"
                  >
                    Mark Resolved
                  </button>
                  <button
                    onClick={() => handleTransition(selected.id, 'verified')}
                    className="px-3 py-1.5 rounded-lg bg-cyan-500/25 hover:bg-cyan-500/35 border border-cyan-400/50 text-xs font-bold text-white"
                  >
                    Verify Baseline Recovery
                  </button>
                </div>
              </GlassCard>

              {/* Post-Resolution Baseline Verification Chart */}
              <GlassCard className="p-5">
                <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                  <div>
                    <h3 className="text-xs font-bold uppercase tracking-[0.14em] text-cyan-200 flex items-center gap-1.5">
                      <TrendingDown className="w-4 h-4 text-emerald-400" /> Post-Resolution Baseline Verification
                    </h3>
                    <p className="text-[11px] text-slate-400 mt-0.5">Comparing meter readings before & after ticket anchor against expected baseline</p>
                  </div>
                  {verification && (
                    <div className="flex items-center gap-3 font-mono text-[11px]">
                      <span className="text-rose-300">Pre avg dev: {verification.pre_avg_abs_deviation_pct ?? '—'}%</span>
                      <span className="text-emerald-300">Post avg dev: {verification.post_avg_abs_deviation_pct ?? '—'}%</span>
                    </div>
                  )}
                </div>

                {verification?.series?.length > 0 ? (
                  <div className="h-[220px]">
                    <ResponsiveContainer width="100%" height="100%">
                      <AreaChart data={verification.series}>
                        <CartesianGrid stroke="rgba(56,189,248,0.08)" strokeDasharray="3 3" />
                        <XAxis dataKey="label" tick={{ fill: '#94a3b8', fontSize: 10 }} interval={4} />
                        <YAxis tick={{ fill: '#94a3b8', fontSize: 10 }} width={52} />
                        <Tooltip contentStyle={{ background: '#041225', border: '1px solid rgba(34,211,238,0.35)', borderRadius: 10, fontSize: 11 }} />
                        <ReferenceLine stroke="#fbbf24" strokeDasharray="4 4" x={verification.series[Math.floor(verification.series.length / 2)]?.label} />
                        <Area type="monotone" dataKey="actual_kwh" name="Actual kWh" stroke="#22d3ee" strokeWidth={2} fill="rgba(34,211,238,0.16)" />
                        <Area type="monotone" dataKey="expected_kwh" name="Expected Baseline" stroke="#10f0a0" strokeWidth={1.6} fill="rgba(16,240,160,0.08)" />
                      </AreaChart>
                    </ResponsiveContainer>
                  </div>
                ) : (
                  <EmptyState title="Waiting for post-resolution readings" description="Upload newer CSV readings to compare before/after baseline performance." />
                )}
              </GlassCard>
            </>
          )}
        </div>
      </div>
    </div>
  )
}
