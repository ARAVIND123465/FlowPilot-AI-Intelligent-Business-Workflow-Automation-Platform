import { useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  CartesianGrid,
  Tooltip,
  ReferenceLine,
} from 'recharts'
import { ArrowUpRight, ChevronLeft, ChevronRight } from 'lucide-react'
import { ANALYTICS_SERIES } from '../../data/mockDashboard'
import { cn } from '../../utils/cn'

type AnalyticsTab = 'workflows' | 'executions' | 'files'
type Timeframe = '7d' | '14d'

interface CustomTooltipProps {
  active?: boolean
  payload?: Array<{ value?: number }>
  unitLabel: string
}

function CustomChartTooltip({ active, payload, unitLabel }: CustomTooltipProps) {
  if (!active || !payload || payload.length === 0) return null
  const val = payload[0]?.value ?? 0
  return (
    <div className="rounded-lg bg-slate-900 px-2.5 py-1 text-[11px] font-semibold text-white shadow-md">
      {val.toLocaleString()} {unitLabel}
    </div>
  )
}

/**
 * Right-rail execution analytics card with segmented category tabs,
 * period selector, and Recharts multi-series line chart.
 */
export function ExecutionAnalyticsPanel() {
  const [activeTab, setActiveTab] = useState<AnalyticsTab>('executions')
  const [timeframe, setTimeframe] = useState<Timeframe>('7d')

  const data = ANALYTICS_SERIES[activeTab][timeframe]

  const unitLabels: Record<AnalyticsTab, string> = {
    workflows: 'active flows',
    executions: 'runs',
    files: 'files',
  }

  const tabs: Array<{ id: AnalyticsTab; label: string }> = [
    { id: 'workflows', label: 'Workflows' },
    { id: 'executions', label: 'Executions' },
    { id: 'files', label: 'Data Files' },
  ]

  return (
    <div className="rounded-2xl border border-slate-200/90 bg-white p-4 sm:p-5 shadow-2xs">
      {/* Header */}
      <div className="flex items-start justify-between gap-2">
        <div>
          <h2 className="text-base font-semibold text-slate-900">Overview</h2>
          <p className="text-xs text-slate-500">Automation system overview</p>
        </div>
        <Link
          to="/executions"
          aria-label="Open full execution analytics"
          title="Open Execution History"
          className="inline-flex h-7 w-7 items-center justify-center rounded-lg border border-slate-200 text-slate-500 hover:bg-slate-50 hover:text-slate-900 transition-colors"
        >
          <ArrowUpRight className="h-3.5 w-3.5" />
        </Link>
      </div>

      {/* Segmented Control */}
      <div className="mt-4 grid grid-cols-3 rounded-xl bg-slate-100/90 p-1">
        {tabs.map((tab) => {
          const active = tab.id === activeTab
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => setActiveTab(tab.id)}
              className={cn(
                'rounded-lg py-1.5 text-xs font-medium transition-all cursor-pointer',
                active
                  ? 'bg-white text-slate-900 shadow-2xs'
                  : 'text-slate-500 hover:text-slate-800',
              )}
            >
              {tab.label}
            </button>
          )
        })}
      </div>

      {/* Period Selector */}
      <div className="mt-4 flex items-center justify-between">
        <select
          aria-label="Select chart timeframe"
          value={timeframe}
          onChange={(e) => setTimeframe(e.target.value as Timeframe)}
          className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 focus:border-brand-500 focus:outline-none cursor-pointer"
        >
          <option value="7d">Last 7 days</option>
          <option value="14d">Last 14 days</option>
        </select>

        <div className="flex items-center gap-1">
          <button
            type="button"
            onClick={() => setTimeframe('14d')}
            aria-label="Previous period"
            className="inline-flex h-7 w-7 items-center justify-center rounded-lg text-slate-400 hover:bg-slate-100 hover:text-slate-700 cursor-pointer"
          >
            <ChevronLeft className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={() => setTimeframe('7d')}
            aria-label="Next period"
            className="inline-flex h-7 w-7 items-center justify-center rounded-lg text-slate-400 hover:bg-slate-100 hover:text-slate-700 cursor-pointer"
          >
            <ChevronRight className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      {/* Recharts Multi-Line Visualization */}
      <div className="mt-3 h-48 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} margin={{ top: 12, right: 8, left: 8, bottom: 0 }}>
            <CartesianGrid
              strokeDasharray="3 3"
              vertical={false}
              stroke="#F1F5F9"
            />
            <XAxis
              dataKey="day"
              axisLine={false}
              tickLine={false}
              tick={{ fill: '#94A3B8', fontSize: 11, fontWeight: 500 }}
              dy={6}
            />
            <ReferenceLine
              x={timeframe === '7d' ? 'W' : 'W4'}
              stroke="#CBD5E1"
              strokeDasharray="3 3"
            />
            <Tooltip
              content={<CustomChartTooltip unitLabel={unitLabels[activeTab]} />}
              cursor={{ stroke: '#94A3B8', strokeDasharray: '3 3' }}
            />
            <Line
              type="linear"
              dataKey="primary"
              stroke="#7C3AED"
              strokeWidth={2}
              dot={{ r: 0 }}
              activeDot={{ r: 4, fill: '#7C3AED', stroke: '#FFFFFF', strokeWidth: 2 }}
            />
            <Line
              type="linear"
              dataKey="secondary"
              stroke="#7DD3FC"
              strokeWidth={1.5}
              dot={false}
            />
            <Line
              type="linear"
              dataKey="tertiary"
              stroke="#F9A8D4"
              strokeWidth={1.5}
              dot={false}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>

      {/* Minimal Legend */}
      <div className="mt-2 flex items-center justify-between border-t border-slate-100 pt-3 text-[11px] text-slate-500">
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2 w-2 rounded-full bg-brand-600" />
          Primary
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2 w-2 rounded-full bg-sky-300" />
          Scheduled
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2 w-2 rounded-full bg-pink-300" />
          Manual
        </span>
      </div>
    </div>
  )
}
