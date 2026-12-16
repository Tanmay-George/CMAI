import React from 'react'

/**
 * Glowing cyan radial gauge inspired by the Water Flow (L/s) HUD dial.
 */
export function MetricGauge({
  value = 150,
  max = 220,
  label = 'Flow',
  subLabel = 'L/s',
  size = 112,
  color = '#22d3ee',
}) {
  const pct = Math.max(0, Math.min(1, value / Math.max(max, 1)))
  const radius = 42
  const circumference = 2 * Math.PI * radius
  const arcLen = circumference * 0.75
  const dashOffset = arcLen * (1 - pct)

  return (
    <div className="relative inline-flex items-center justify-center" style={{ width: size, height: size }}>
      <svg viewBox="0 0 100 100" className="w-full h-full">
        <defs>
          <linearGradient id={`gauge-grad-${label}`} x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor={color} />
            <stop offset="100%" stopColor="#10f0a0" />
          </linearGradient>
        </defs>
        {/* Outer tick ring */}
        <circle
          cx="50"
          cy="50"
          r="47"
          fill="none"
          stroke="rgba(56,189,248,0.16)"
          strokeWidth="1"
          strokeDasharray="2 5"
        />
        {/* Background track */}
        <circle
          cx="50"
          cy="50"
          r={radius}
          fill="none"
          stroke="rgba(15, 45, 78, 0.9)"
          strokeWidth="7"
          strokeLinecap="round"
          strokeDasharray={`${arcLen} ${circumference}`}
          transform="rotate(135 50 50)"
        />
        {/* Active glowing arc */}
        <circle
          cx="50"
          cy="50"
          r={radius}
          fill="none"
          stroke={`url(#gauge-grad-${label})`}
          strokeWidth="7"
          strokeLinecap="round"
          strokeDasharray={`${arcLen} ${circumference}`}
          strokeDashoffset={dashOffset}
          transform="rotate(135 50 50)"
          style={{ filter: `drop-shadow(0 0 6px ${color})`, transition: 'stroke-dashoffset 0.7s ease' }}
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
        <span className="text-lg font-bold tracking-tight text-white font-mono leading-none">
          {typeof value === 'number' ? Math.round(value) : value}
        </span>
        <span className="text-[10px] uppercase tracking-wider text-cyan-300/80 mt-0.5">{subLabel}</span>
        <span className="text-[9px] text-slate-400 mt-0.5">{label}</span>
      </div>
    </div>
  )
}
