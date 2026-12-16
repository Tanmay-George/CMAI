import React from 'react'

export function GlassCard({ children, className = '', strong = false, onClick }) {
  return (
    <div
      onClick={onClick}
      className={`hud-card rounded-xl ${strong ? 'hud-card-strong' : ''} ${
        onClick ? 'cursor-pointer hover:border-cyan-400/50 transition-colors' : ''
      } ${className}`}
    >
      {children}
    </div>
  )
}
