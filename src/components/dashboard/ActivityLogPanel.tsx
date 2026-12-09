import { useMemo, useState } from 'react'
import {
  CheckCircle2,
  FileSpreadsheet,
  AlertTriangle,
  XCircle,
  Zap,
  Search,
} from 'lucide-react'
import { ACTIVITY_FEED, type ActivityFeedItem } from '../../data/mockDashboard'
import { EmptyState } from '../ui/EmptyState'
import { cn } from '../../utils/cn'

const toneConfig: Record<
  ActivityFeedItem['tone'],
  { bg: string; text: string; labelColor: string; Icon: typeof CheckCircle2 }
> = {
  emerald: {
    bg: 'bg-emerald-50 border-emerald-200/70',
    text: 'text-emerald-600',
    labelColor: 'text-emerald-600',
    Icon: CheckCircle2,
  },
  sky: {
    bg: 'bg-sky-50 border-sky-200/70',
    text: 'text-sky-600',
    labelColor: 'text-sky-600',
    Icon: FileSpreadsheet,
  },
  amber: {
    bg: 'bg-amber-50 border-amber-200/70',
    text: 'text-amber-600',
    labelColor: 'text-amber-600',
    Icon: AlertTriangle,
  },
  rose: {
    bg: 'bg-rose-50 border-rose-200/70',
    text: 'text-rose-600',
    labelColor: 'text-rose-600',
    Icon: XCircle,
  },
  violet: {
    bg: 'bg-brand-50 border-brand-200/70',
    text: 'text-brand-600',
    labelColor: 'text-brand-600',
    Icon: Zap,
  },
}

/**
 * Right-rail Activity Log card showing recent automation events with filter & search.
 */
export function ActivityLogPanel() {
  const [filterMode, setFilterMode] = useState<'latest' | 'alerts'>('latest')
  const [showSearch, setShowSearch] = useState(false)
  const [query, setQuery] = useState('')

  const items = useMemo(() => {
    return ACTIVITY_FEED.filter((item) => {
      if (filterMode === 'alerts' && item.tone !== 'amber' && item.tone !== 'rose') {
        return false
      }
      if (!query.trim()) return true
      const q = query.toLowerCase()
      return (
        item.title.toLowerCase().includes(q) ||
        item.categoryLabel.toLowerCase().includes(q)
      )
    })
  }, [filterMode, query])

  return (
    <div className="rounded-2xl border border-slate-200/90 bg-white p-4 sm:p-5 shadow-2xs">
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-base font-semibold text-slate-900">Activity Log</h2>
        <div className="flex items-center gap-1.5">
          <select
            aria-label="Filter activity feed"
            value={filterMode}
            onChange={(e) => setFilterMode(e.target.value as 'latest' | 'alerts')}
            className="rounded-lg border border-slate-200 bg-white px-2 py-1 text-xs font-medium text-slate-600 focus:border-brand-500 focus:outline-none cursor-pointer"
          >
            <option value="latest">Latest</option>
            <option value="alerts">Alerts only</option>
          </select>

          <button
            type="button"
            onClick={() => setShowSearch((prev) => !prev)}
            aria-label="Search activity log"
            className={cn(
              'inline-flex h-7 w-7 items-center justify-center rounded-lg border transition-colors cursor-pointer',
              showSearch
                ? 'border-brand-300 bg-brand-50 text-brand-600'
                : 'border-slate-200 bg-white text-slate-500 hover:bg-slate-50',
            )}
          >
            <Search className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      {showSearch && (
        <div className="mt-3">
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Filter activity events..."
            className="h-8 w-full rounded-lg border border-slate-200 bg-slate-50 px-3 text-xs text-slate-900 focus:border-brand-500 focus:bg-white focus:outline-none"
          />
        </div>
      )}

      <div className="mt-3.5 space-y-2.5">
        {items.length === 0 ? (
          <EmptyState
            title="No matching activity"
            description="Try clearing the search query or switching back to Latest events."
            className="py-6"
          />
        ) : (
          items.map((item) => {
            const cfg = toneConfig[item.tone]
            const Icon = cfg.Icon
            return (
              <div
                key={item.id}
                className="flex items-center justify-between gap-3 rounded-xl border border-slate-100 bg-slate-50/50 px-3 py-2.5 transition-colors hover:bg-slate-50"
              >
                <div className="flex items-center gap-3 min-w-0">
                  <div
                    className={cn(
                      'flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border',
                      cfg.bg,
                      cfg.text,
                    )}
                  >
                    <Icon className="h-4 w-4" aria-hidden="true" />
                  </div>
                  <div className="min-w-0">
                    <p className={cn('text-[11px] font-semibold', cfg.labelColor)}>
                      {item.categoryLabel}
                    </p>
                    <p className="truncate text-xs font-semibold text-slate-900">
                      {item.title}
                    </p>
                  </div>
                </div>
                <span className="shrink-0 text-[11px] font-medium text-slate-400 tabular-nums">
                  {item.time}
                </span>
              </div>
            )
          })
        )}
      </div>
    </div>
  )
}
