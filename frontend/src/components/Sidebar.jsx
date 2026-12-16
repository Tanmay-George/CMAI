import React from 'react'
import { NavLink } from 'react-router-dom'
import {
  Home,
  Building2,
  Zap,
  ShieldAlert,
  Wrench,
  Leaf,
  LineChart,
  Activity,
} from 'lucide-react'

const NAV_ITEMS = [
  { to: '/', label: 'Overview', icon: Home },
  { to: '/buildings', label: 'Buildings', icon: Building2 },
  { to: '/utilities', label: 'Utilities', icon: Zap },
  { to: '/investigation', label: 'Investigation', icon: ShieldAlert },
  { to: '/maintenance', label: 'Maintenance', icon: Wrench },
  { to: '/sustainability', label: 'Sustainability', icon: Leaf },
  { to: '/analytics', label: 'Analytics', icon: LineChart },
  { to: '/operations', label: 'Operations', icon: Activity },
]

export function Sidebar({ openMobile, onCloseMobile }) {
  return (
    <>
      {openMobile && (
        <div
          className="fixed inset-0 bg-black/60 z-40 lg:hidden backdrop-blur-sm"
          onClick={onCloseMobile}
        />
      )}
      <aside
        className={`fixed lg:static inset-y-0 left-0 z-50 w-[86px] xl:w-[104px] shrink-0 flex flex-col items-center py-4 bg-[#040e1f]/90 border-r border-cyan-500/20 backdrop-blur-xl transition-transform duration-200 ${
          openMobile ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
        }`}
      >
        {/* Minimal glowing logo emblem */}
        <div className="mb-6 flex flex-col items-center gap-1">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-cyan-400/25 to-emerald-400/15 border border-cyan-400/40 flex items-center justify-center shadow-[0_0_20px_rgba(34,211,238,0.28)]">
            <svg viewBox="0 0 24 24" className="w-6 h-6 text-cyan-300" fill="none" stroke="currentColor" strokeWidth="1.8">
              <path d="M12 2L3 7v10l9 5 9-5V7l-9-5z" />
              <path d="M12 22V12" />
              <path d="M21 7l-9 5-9-5" />
              <circle cx="12" cy="12" r="2" fill="#10f0a0" stroke="none" />
            </svg>
          </div>
          <span className="text-[9px] font-bold tracking-[0.2em] text-cyan-300/80 uppercase">CM·AI</span>
        </div>

        <nav className="flex-1 w-full flex flex-col gap-1.5 px-1.5 overflow-y-auto">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              onClick={onCloseMobile}
              className={({ isActive }) =>
                `relative group flex flex-col items-center justify-center gap-1 py-2.5 px-1 rounded-xl text-[10px] font-medium transition-all ${
                  isActive
                    ? 'bg-gradient-to-r from-cyan-500/25 via-sky-500/15 to-transparent text-cyan-200 border border-cyan-400/40 shadow-[0_0_18px_rgba(34,211,238,0.22)]'
                    : 'text-slate-400 hover:text-cyan-200 hover:bg-cyan-500/5 border border-transparent'
                }`
              }
            >
              {({ isActive }) => (
                <>
                  {isActive && (
                    <span className="absolute -left-1.5 top-2.5 bottom-2.5 w-1 rounded-r-full bg-cyan-300 shadow-[0_0_12px_#22d3ee]" />
                  )}
                  <Icon className="w-[18px] h-[18px]" strokeWidth={1.7} />
                  <span className="truncate max-w-full tracking-wide">{label}</span>
                </>
              )}
            </NavLink>
          ))}
        </nav>

        <div className="mt-4 pt-3 border-t border-cyan-500/15 w-full text-center px-1">
          <span className="inline-block w-2 h-2 rounded-full bg-emerald-400 shadow-[0_0_8px_#34d399]" />
          <p className="text-[9px] text-slate-500 mt-1 uppercase tracking-wider">v1.0</p>
        </div>
      </aside>
    </>
  )
}
