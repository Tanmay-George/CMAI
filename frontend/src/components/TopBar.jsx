import React, { useEffect, useState } from 'react'
import { Menu, RefreshCw, Database } from 'lucide-react'

export function TopBar({ title, subtitle, onMenuClick, onRefresh, refreshing }) {
  const [clock, setClock] = useState('')

  useEffect(() => {
    const tick = () => {
      const now = new Date()
      const d = now.toLocaleDateString('en-US', {
        month: 'short',
        day: '2-digit',
        year: 'numeric',
      }).toUpperCase()
      const t = now.toLocaleTimeString('en-US', {
        hour: '2-digit',
        minute: '2-digit',
        hour12: true,
      })
      setClock(`${d} | ${t}`)
    }
    tick()
    const id = setInterval(tick, 30000)
    return () => clearInterval(id)
  }, [])

  return (
    <header className="relative h-[64px] shrink-0 flex items-center justify-between px-4 lg:px-6 border-b border-cyan-500/20 bg-[#040d1d]/80 backdrop-blur-xl overflow-hidden">
      {/* Subtle moving light beam */}
      <div className="pointer-events-none absolute inset-x-0 bottom-0 h-[1px] bg-gradient-to-r from-transparent via-cyan-400/60 to-transparent" />
      <div className="pointer-events-none absolute inset-y-0 w-44 bg-gradient-to-r from-transparent via-cyan-400/[0.04] to-transparent header-scan" />

      <div className="flex items-center gap-3 min-w-0">
        <button
          onClick={onMenuClick}
          className="lg:hidden p-2 rounded-lg border border-cyan-500/25 text-cyan-300 hover:bg-cyan-500/10"
          aria-label="Open navigation"
        >
          <Menu className="w-5 h-5" />
        </button>

        <div className="min-w-0">
          <div className="flex items-center gap-2.5">
            <h1 className="font-display font-bold text-sm sm:text-base lg:text-lg tracking-[0.09em] uppercase text-white truncate">
              CAMPUSMIND AI <span className="text-cyan-400 font-semibold">- {title || 'SMART UNIVERSITY OPERATIONS'}</span>
            </h1>
          </div>
          <p className="text-[11px] text-slate-400 tracking-wide truncate hidden sm:block">
            {subtitle || 'Real-time Anomaly Detection · Investigation · Maintenance Digital Twin'}
          </p>
        </div>
      </div>

      <div className="flex items-center gap-2.5 shrink-0">
        <div
          className="hidden md:flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-amber-500/10 border border-amber-400/30 text-amber-200/90 text-[10px] font-medium tracking-wider uppercase"
          title="Demo uses clearly labelled synthetic readings and CSV uploads, never claimed as live physical meters."
        >
          <Database className="w-3 h-3" />
          Synthetic Demo Data
        </div>

        <span className="hidden xl:inline-block font-mono text-[11px] text-slate-300 tracking-wider px-2.5 py-1 rounded-md bg-slate-900/60 border border-cyan-500/20">
          {clock}
        </span>

        {onRefresh && (
          <button
            onClick={onRefresh}
            className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-cyan-500/10 hover:bg-cyan-500/20 border border-cyan-400/30 text-cyan-200 text-xs font-medium transition-colors"
            title="Refresh live data"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${refreshing ? 'animate-spin' : ''}`} />
            <span className="hidden sm:inline">Refresh</span>
          </button>
        )}
      </div>
    </header>
  )
}
