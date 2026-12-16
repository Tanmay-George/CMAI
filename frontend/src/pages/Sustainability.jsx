import React, { useEffect, useState } from 'react'
import { Leaf, Sun, Droplets, Wind, Info } from 'lucide-react'
import { api } from '../services/api'
import { GlassCard } from '../components/GlassCard'
import { MetricGauge } from '../components/MetricGauge'
import { StatusBadge } from '../components/StatusBadge'
import { LoadingState } from '../components/States'

export default function Sustainability() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    api.getSustainability().then(setData).finally(() => setLoading(false))
  }, [])

  if (loading) return <LoadingState label="Loading sustainability metrics…" />
  if (!data) return null

  return (
    <div className="space-y-4 pb-6">
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <GlassCard strong className="p-4">
          <p className="text-[11px] uppercase tracking-wider text-emerald-300 font-bold flex items-center gap-1.5">
            <Leaf className="w-3.5 h-3.5" /> Savings vs Static Baseline
          </p>
          <p className="text-3xl font-bold font-mono text-white mt-2">{data.savings_pct_vs_static}%</p>
          <p className="text-[11px] text-slate-400 mt-1">~{Math.round(data.estimated_kwh_saved_vs_static).toLocaleString()} kWh avoided (30d)</p>
        </GlassCard>

        <GlassCard className="p-4">
          <p className="text-[11px] uppercase tracking-wider text-cyan-300 font-bold flex items-center gap-1.5">
            <Leaf className="w-3.5 h-3.5" /> Est. CO₂e Avoided
          </p>
          <p className="text-3xl font-bold font-mono text-white mt-2">{(data.co2_avoided_kg / 1000).toFixed(2)} t</p>
          <p className="text-[11px] text-slate-400 mt-1">Factor: {data.grid_emission_factor_kg_per_kwh} kg CO₂e / kWh</p>
        </GlassCard>

        <GlassCard className="p-4">
          <p className="text-[11px] uppercase tracking-wider text-amber-300 font-bold flex items-center gap-1.5">
            <Sun className="w-3.5 h-3.5" /> Solar Rooftop Offset (Est.)
          </p>
          <p className="text-3xl font-bold font-mono text-white mt-2">{Math.round(data.solar_rooftop_offset_kwh).toLocaleString()}</p>
          <p className="text-[11px] text-slate-400 mt-1">kWh illustrative 18% rooftop share</p>
        </GlassCard>

        <GlassCard className="p-4">
          <p className="text-[11px] uppercase tracking-wider text-sky-300 font-bold flex items-center gap-1.5">
            <Droplets className="w-3.5 h-3.5" /> Greywater Recycled
          </p>
          <p className="text-3xl font-bold font-mono text-white mt-2">{data.water_recycling.recycling_ratio_pct}%</p>
          <p className="text-[11px] text-slate-400 mt-1">{data.water_recycling.greywater_lps} / {data.water_recycling.main_lps} L/s (Simulated)</p>
        </GlassCard>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <GlassCard className="lg:col-span-4 p-5 flex flex-col items-center justify-center text-center gap-3">
          <div className="flex items-center gap-2 self-start">
            <Droplets className="w-4 h-4 text-cyan-400" />
            <h2 className="text-xs font-bold uppercase tracking-[0.14em] text-cyan-200">Water Reclamation Loop</h2>
          </div>
          <MetricGauge
            value={data.water_recycling.greywater_lps}
            max={data.water_recycling.main_lps}
            label="Recycled"
            subLabel="L/s"
            size={156}
            color="#10f0a0"
          />
          <p className="text-xs text-slate-400 max-w-xs">
            Simulated campus greywater reclamation feeds cooling tower make-up & rooftop gardens.
          </p>
          <StatusBadge value="synthetic" label="Simulated Telemetry" />
        </GlassCard>

        <GlassCard className="lg:col-span-8 p-5">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-xs font-bold uppercase tracking-[0.14em] text-cyan-200 flex items-center gap-1.5">
              <Wind className="w-4 h-4 text-cyan-400" /> Building Air Quality & Comfort Matrix
            </h2>
            <StatusBadge value="synthetic" label="Simulated Telemetry" />
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="text-[10px] uppercase tracking-wider text-slate-400 border-b border-cyan-500/15">
                <tr>
                  <th className="py-2 pr-4">Building</th>
                  <th className="py-2 pr-4">AQI</th>
                  <th className="py-2 pr-4">CO₂ <span className="normal-case">(ppm)</span></th>
                  <th className="py-2 pr-4">PM2.5 <span className="normal-case">(µg/m³)</span></th>
                  <th className="py-2">Comfort</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-cyan-500/10 font-mono">
                {data.air_quality.by_building.map((b) => (
                  <tr key={b.building_id} className="hover:bg-cyan-500/5">
                    <td className="py-2.5 pr-4 font-sans font-semibold text-white">{b.building_name}</td>
                    <td className="py-2.5 pr-4 text-emerald-300">{b.aqi}</td>
                    <td className="py-2.5 pr-4 text-cyan-200">{b.co2_ppm}</td>
                    <td className="py-2.5 pr-4 text-sky-200">{b.pm25_ug_m3}</td>
                    <td className="py-2.5 font-sans text-slate-300">{b.comfort_status}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </GlassCard>
      </div>

      <div className="px-4 py-3 rounded-xl bg-cyan-500/5 border border-cyan-500/20 text-xs text-slate-300 flex items-start gap-2.5">
        <Info className="w-4 h-4 text-cyan-400 shrink-0 mt-0.5" />
        <span><strong>Transparency note:</strong> {data.disclosure}</span>
      </div>
    </div>
  )
}
