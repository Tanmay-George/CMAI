import React from 'react'
import { AlertTriangle, RefreshCw } from 'lucide-react'

export class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props)
    this.state = { hasError: false, message: '' }
  }

  static getDerivedStateFromError(error) {
    return { hasError: true, message: error?.message || 'Unexpected rendering error' }
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="flex flex-col items-center justify-center min-h-[320px] p-8 text-center hud-card rounded-2xl m-6">
          <AlertTriangle className="w-10 h-10 text-amber-400 mb-3" />
          <h2 className="text-lg font-bold text-white">Display Error</h2>
          <p className="text-sm text-slate-400 mt-1 max-w-md">{this.state.message}</p>
          <button
            onClick={() => window.location.reload()}
            className="mt-4 flex items-center gap-2 px-4 py-2 rounded-lg bg-cyan-500/20 border border-cyan-400/40 text-cyan-200 text-xs font-semibold hover:bg-cyan-500/30"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Reload View
          </button>
        </div>
      )
    }
    return this.props.children
  }
}
