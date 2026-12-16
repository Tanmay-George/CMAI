import React from 'react'
import { useNavigate } from 'react-router-dom'

export function AlertTicker({ ticker = [] }) {
  const navigate = useNavigate()
  const items =
    ticker.length > 0
      ? ticker
      : [
          { level: 'alert', label: 'Alert', text: 'Chiller 3 Maintenance Due' },
          { level: 'warning', label: 'Warning', text: 'High Foot Traffic, Library Zone B' },
          { level: 'system', label: 'System', text: 'All Services Operational' },
        ]

  const colorMap = {
    alert: 'text-rose-400',
    warning: 'text-amber-300',
    system: 'text-emerald-300',
  }

  return (
    <footer className="h-[34px] shrink-0 flex items-center justify-center px-4 border-t border-cyan-500/20 bg-[#030a16]/95 text-[11px] tracking-wide overflow-x-auto">
      <div className="flex items-center gap-4 whitespace-nowrap">
        {items.map((item, idx) => (
          <React.Fragment key={`${item.label}-${idx}`}>
            {idx > 0 && <span className="text-cyan-500/40">|</span>}
            <button
              onClick={() =>
                navigate(
                  item.level === 'alert'
                    ? '/investigation'
                    : item.level === 'warning'
                    ? '/buildings'
                    : '/operations'
                )
              }
              className="hover:underline underline-offset-4 transition-opacity hover:opacity-90"
            >
              <span className={`font-semibold ${colorMap[item.level] || 'text-cyan-300'}`}>
                {item.label}:
              </span>{' '}
              <span className="text-slate-300">{item.text}</span>
            </button>
          </React.Fragment>
        ))}
      </div>
    </footer>
  )
}
