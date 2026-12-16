import React, { useState } from 'react'

/**
 * Interactive 5-building Campus Digital Twin overlaid directly onto our
 * photorealistic dark navy isometric campus visualization (`campus-twin.png`).
 */
export function CampusTwinMap({ buildings = [], selectedId = null, onSelect }) {
  const [hoveredId, setHoveredId] = useState(null)

  const pinColor = (status) => {
    if (status === 'critical') return { core: '#fb7185', ring: 'rgba(244,63,94,0.65)', glow: 'shadow-[0_0_24px_rgba(244,63,94,0.8)]' }
    if (status === 'warning') return { core: '#fbbf24', ring: 'rgba(245,158,11,0.65)', glow: 'shadow-[0_0_20px_rgba(245,158,11,0.75)]' }
    return { core: '#22d3ee', ring: 'rgba(34,211,238,0.6)', glow: 'shadow-[0_0_20px_rgba(34,211,238,0.75)]' }
  }

  return (
    <div className="relative w-full h-full min-h-[340px] flex items-center justify-center select-none overflow-hidden rounded-2xl">
      {/* Ambient cyan halo underneath campus */}
      <div
        className="pointer-events-none absolute inset-0"
        style={{
          background:
            'radial-gradient(circle at 50% 50%, rgba(14,165,233,0.16) 0%, rgba(3,11,24,0) 68%)',
        }}
      />

      {/* Wrapper locking exact aspect ratio so pins always land cleanly on rooftops! */}
      <div className="relative w-full max-w-[1080px] aspect-[16/9]">
        <img
          src="/campus-twin.png"
          alt="Isometric 3D Campus Digital Twin showing 5 connected university buildings"
          className="w-full h-full object-contain scale-[1.04] twin-vignette pointer-events-none"
        />

        {/* Interactive pulsing building nodes */}
        {buildings.map((b) => {
          const palette = pinColor(b.status)
          const active = selectedId === b.id || hoveredId === b.id
          return (
            <button
              key={b.id}
              type="button"
              onClick={() => onSelect && onSelect(b)}
              onMouseEnter={() => setHoveredId(b.id)}
              onMouseLeave={() => setHoveredId(null)}
              style={{ left: `${b.map_x}%`, top: `${b.map_y}%` }}
              className="absolute -translate-x-1/2 -translate-y-1/2 group focus:outline-none z-20"
              aria-label={`Inspect ${b.name}`}
            >
              {/* Animated outer radar ring */}
              <span
                className="pin-pulse absolute left-1/2 top-1/2 w-10 h-10 rounded-full pointer-events-none"
                style={{ border: `2px solid ${palette.ring}` }}
              />
              {/* Core node */}
              <span
                className={`relative flex items-center justify-center w-6 h-6 rounded-full border-2 border-white/90 transition-transform ${
                  active ? 'scale-125' : 'group-hover:scale-115'
                } ${palette.glow}`}
                style={{ backgroundColor: palette.core }}
              >
                <span className="w-2 h-2 rounded-full bg-white" />
              </span>

              {/* Floating pill label positioned per building to prevent any overlap */}
              <span
                className={`absolute left-1/2 -translate-x-1/2 ${
                  b.id === 1 || b.id === 3 ? 'bottom-7' : 'top-7'
                } px-2.5 py-0.5 rounded-full text-[10px] font-semibold tracking-wide whitespace-nowrap border backdrop-blur-md transition-all ${
                  active
                    ? 'bg-[#071f3b]/95 text-white border-cyan-300/70 scale-105'
                    : 'bg-[#041226]/85 text-cyan-100 border-cyan-500/35'
                }`}
              >
                {b.name}
                {b.open_anomalies > 0 && (
                  <span className="ml-1.5 inline-flex items-center px-1.5 rounded-full bg-rose-500/30 text-rose-200 text-[9px]">
                    {b.open_anomalies}
                  </span>
                )}
              </span>

              {/* Hover telemetry tooltip */}
              {hoveredId === b.id && (
                <div className="pointer-events-none absolute left-1/2 -translate-x-1/2 bottom-9 w-52 p-2.5 rounded-xl bg-[#041122]/95 border border-cyan-400/50 shadow-[0_10px_30px_rgba(0,0,0,0.65)] text-left z-30 backdrop-blur-xl">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-bold text-white">{b.name}</span>
                    <span
                      className="text-[9px] uppercase font-bold px-1.5 py-0.5 rounded-full"
                      style={{
                        color: palette.core,
                        backgroundColor: 'rgba(15,23,42,0.8)',
                        border: `1px solid ${palette.ring}`,
                      }}
                    >
                      {b.status}
                    </span>
                  </div>
                  <div className="mt-1.5 grid grid-cols-2 gap-1 text-[10px] font-mono">
                    <div>
                      <p className="text-slate-400">Latest</p>
                      <p className="text-cyan-300 font-semibold">{b.latest_kwh?.toFixed(1) ?? '—'} kWh</p>
                    </div>
                    <div>
                      <p className="text-slate-400">Expected</p>
                      <p className="text-emerald-300 font-semibold">{b.expected_kwh?.toFixed(1) ?? '—'} kWh</p>
                    </div>
                  </div>
                  <p className="mt-1.5 text-[9px] text-slate-400 truncate">{b.chiller_zone}</p>
                </div>
              )}
            </button>
          )
        })}
      </div>
    </div>
  )
}
