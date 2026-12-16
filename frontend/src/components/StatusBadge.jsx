import React from 'react'

const STYLES = {
  critical: 'bg-rose-500/20 text-rose-300 border-rose-500/40',
  high: 'bg-orange-500/20 text-orange-300 border-orange-500/40',
  medium: 'bg-amber-500/20 text-amber-300 border-amber-500/40',
  low: 'bg-sky-500/20 text-sky-300 border-sky-500/40',
  open: 'bg-rose-500/15 text-rose-300 border-rose-500/35',
  investigated: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/35',
  ticketed: 'bg-amber-500/15 text-amber-300 border-amber-500/35',
  in_progress: 'bg-amber-500/15 text-amber-300 border-amber-500/35',
  resolved: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/35',
  verified: 'bg-emerald-500/25 text-emerald-200 border-emerald-400/50',
  operational: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/35',
  warning: 'bg-amber-500/15 text-amber-300 border-amber-500/35',
  maintenance_due: 'bg-rose-500/15 text-rose-300 border-rose-500/35',
  healthy: 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40',
  degraded: 'bg-amber-500/20 text-amber-300 border-amber-500/40',
  unhealthy: 'bg-rose-500/20 text-rose-300 border-rose-500/40',
  success: 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40',
  partial: 'bg-amber-500/20 text-amber-300 border-amber-500/40',
  failed: 'bg-rose-500/20 text-rose-300 border-rose-500/40',
  llm: 'bg-violet-500/20 text-violet-200 border-violet-400/40',
  deterministic_fallback: 'bg-cyan-500/15 text-cyan-200 border-cyan-400/35',
  synthetic: 'bg-slate-700/60 text-cyan-200/90 border-cyan-500/25',
}

export function StatusBadge({ value, label, className = '' }) {
  const key = String(value || '').toLowerCase()
  const style = STYLES[key] || 'bg-slate-700/50 text-slate-300 border-slate-600/50'
  const text = label || String(value || '').replace(/_/g, ' ')
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-semibold uppercase tracking-wider border whitespace-nowrap ${style} ${className}`}
    >
      {text}
    </span>
  )
}
