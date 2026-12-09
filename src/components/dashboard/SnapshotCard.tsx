import { Info } from 'lucide-react'
import { cn } from '../../utils/cn'

export type SnapshotVisualKind =
  | 'radial-arc'
  | 'bars-equalizer'
  | 'tick-meter'
  | 'stepped-blocks'

interface SnapshotCardProps {
  title: string
  subtitle: string
  value: string
  secondaryValue?: string
  badgeLabel?: string
  badgeTone?: 'brand' | 'emerald' | 'rose' | 'neutral'
  tooltipText: string
  visual: SnapshotVisualKind
}

const badgeStyles = {
  brand: 'bg-brand-50 text-brand-700 ring-1 ring-brand-200/70',
  emerald: 'bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200/70',
  rose: 'bg-rose-50 text-rose-700 ring-1 ring-rose-200/70',
  neutral: 'bg-slate-100 text-slate-700',
}

function MiniVisual({ kind }: { kind: SnapshotVisualKind }) {
  if (kind === 'radial-arc') {
    const tickCount = 21
    const activeTicks = 17
    return (
      <div className="flex h-12 items-end justify-center pt-1" aria-hidden="true">
        <svg viewBox="0 0 120 56" className="h-12 w-full max-w-[136px] overflow-visible">
          {Array.from({ length: tickCount }, (_, i) => {
            const angleDeg = -180 + (i / (tickCount - 1)) * 180
            const rad = (angleDeg * Math.PI) / 180
            const cx = 60
            const cy = 50
            const rInner = 34
            const rOuter = i === activeTicks - 1 ? 47 : 44
            const x1 = cx + rInner * Math.cos(rad)
            const y1 = cy + rInner * Math.sin(rad)
            const x2 = cx + rOuter * Math.cos(rad)
            const y2 = cy + rOuter * Math.sin(rad)
            const isActive = i < activeTicks
            const isMarker = i === activeTicks - 1
            return (
              <line
                key={i}
                x1={x1}
                y1={y1}
                x2={x2}
                y2={y2}
                stroke={
                  isMarker
                    ? '#4C1D95'
                    : isActive
                      ? i > 10
                        ? '#7C3AED'
                        : '#C4B5FD'
                      : '#E2E8F0'
                }
                strokeWidth={isMarker ? 3 : 2.3}
                strokeLinecap="round"
              />
            )
          })}
        </svg>
      </div>
    )
  }

  if (kind === 'bars-equalizer') {
    const bars = [
      { h: 52, c: 'bg-brand-200' },
      { h: 38, c: 'bg-brand-300' },
      { h: 74, c: 'bg-brand-500' },
      { h: 61, c: 'bg-brand-600' },
      { h: 86, c: 'bg-brand-600' },
      { h: 48, c: 'bg-sky-200' },
      { h: 92, c: 'bg-brand-700' },
      { h: 66, c: 'bg-brand-400' },
      { h: 78, c: 'bg-brand-500' },
      { h: 56, c: 'bg-pink-200' },
    ]
    return (
      <div className="flex h-12 items-end justify-between gap-1 pt-2" aria-hidden="true">
        {bars.map((bar, idx) => (
          <div
            key={idx}
            className={cn('w-1.5 rounded-full transition-all duration-200', bar.c)}
            style={{ height: `${bar.h}%` }}
          />
        ))}
      </div>
    )
  }

  if (kind === 'tick-meter') {
    const ticks = Array.from({ length: 18 }, (_, i) => i)
    return (
      <div className="relative flex h-12 items-end justify-between gap-[3px] pt-4" aria-hidden="true">
        <span className="absolute right-3 top-0 rounded bg-slate-900 px-1.5 py-0.5 text-[9px] font-semibold text-white">
          94%
        </span>
        {ticks.map((i) => {
          const active = i <= 15
          const highlight = i === 15
          return (
            <div
              key={i}
              className={cn(
                'w-1 rounded-full',
                highlight
                  ? 'h-8 bg-slate-900'
                  : active
                    ? 'h-5 bg-emerald-500/85'
                    : 'h-4 bg-slate-200',
              )}
            />
          )
        })}
      </div>
    )
  }

  return (
    <div className="grid grid-cols-3 items-end gap-1.5 h-12 pt-2" aria-hidden="true">
      <div className="h-6 rounded-t-md bg-rose-100/90 border border-rose-200/60" />
      <div className="h-10 rounded-t-md bg-brand-100/80 border border-brand-200/60" />
      <div className="h-7 rounded-t-md bg-emerald-100/80 border border-emerald-200/60" />
    </div>
  )
}

/**
 * Compact Quick Snapshot KPI card with embedded micro-visualization.
 */
export function SnapshotCard({
  title,
  subtitle,
  value,
  secondaryValue,
  badgeLabel,
  badgeTone = 'neutral',
  tooltipText,
  visual,
}: SnapshotCardProps) {
  return (
    <div className="group flex flex-col justify-between rounded-2xl border border-slate-200/90 bg-white p-4 shadow-2xs transition-all duration-150 hover:border-slate-300 hover:shadow-xs">
      <div>
        <div className="flex items-center justify-between gap-1.5">
          <h3 className="text-[13px] font-medium text-slate-800 truncate">{title}</h3>
          <span title={tooltipText} className="text-slate-300 hover:text-slate-500 cursor-help">
            <Info className="h-3.5 w-3.5" aria-hidden="true" />
          </span>
        </div>
        <p className="mt-0.5 text-[11px] text-slate-400">{subtitle}</p>

        <div className="mt-3 flex items-baseline gap-2 flex-wrap">
          <span className="text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">
            {value}
            {secondaryValue && (
              <span className="text-sm font-medium text-slate-400">
                {secondaryValue}
              </span>
            )}
          </span>
          {badgeLabel && (
            <span
              className={cn(
                'rounded-full px-2 py-0.5 text-[10px] font-semibold',
                badgeStyles[badgeTone],
              )}
            >
              {badgeLabel}
            </span>
          )}
        </div>
      </div>

      <MiniVisual kind={visual} />
    </div>
  )
}
