import React from 'react'
import { AlertCircle, Inbox, Loader2, RefreshCw } from 'lucide-react'

export function LoadingState({ label = 'Loading campus telemetry…' }) {
  return (
    <div className="flex flex-col items-center justify-center min-h-[260px] gap-3 text-cyan-300/80">
      <Loader2 className="w-8 h-8 animate-spin" />
      <p className="text-xs tracking-wider uppercase font-mono">{label}</p>
    </div>
  )
}

export function ErrorState({ message = 'Could not reach the CampusMind API.', onRetry }) {
  return (
    <div className="hud-card rounded-xl p-6 flex flex-col items-center justify-center text-center gap-3 my-4">
      <AlertCircle className="w-8 h-8 text-rose-400" />
      <p className="text-sm text-rose-200 font-medium">{message}</p>
      <p className="text-xs text-slate-400 max-w-md">
        Ensure the FastAPI backend is running and accessible on the configured API URL.
      </p>
      {onRetry && (
        <button
          onClick={onRetry}
          className="mt-1 flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-cyan-500/15 border border-cyan-400/35 text-cyan-200 text-xs font-semibold hover:bg-cyan-500/25"
        >
          <RefreshCw className="w-3.5 h-3.5" /> Retry
        </button>
      )}
    </div>
  )
}

export function EmptyState({ title = 'No records yet', description = 'Try adjusting filters or running a detection scan.' }) {
  return (
    <div className="flex flex-col items-center justify-center py-12 px-4 text-center text-slate-400">
      <Inbox className="w-8 h-8 text-cyan-500/40 mb-2" />
      <p className="text-sm font-medium text-slate-200">{title}</p>
      <p className="text-xs mt-1 max-w-sm">{description}</p>
    </div>
  )
}
