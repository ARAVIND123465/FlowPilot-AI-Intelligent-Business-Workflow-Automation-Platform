import { Server, Database, RotateCw, Clock } from 'lucide-react'
import { useSystemHealth } from '../../hooks/useSystemHealth'
import { Badge, type BadgeVariant } from '../ui/Badge'
import { Alert } from '../ui/Alert'
import type { ServiceConnectivity } from '../../types/api.types'
import { cn } from '../../utils/cn'

const connectivityBadge: Record<
  ServiceConnectivity,
  { label: string; variant: BadgeVariant }
> = {
  checking: { label: 'Checking...', variant: 'brand' },
  connected: { label: 'Connected', variant: 'success' },
  unavailable: { label: 'Unavailable', variant: 'error' },
}

/**
 * Compact live connectivity widget powered by GET /, GET /health, and GET /health/db.
 */
export function SystemConnectionStatus() {
  const { health, isLoading, checkNow } = useSystemHealth()

  const backendBadge = connectivityBadge[health.backendStatus]
  const databaseBadge = connectivityBadge[health.databaseStatus]

  const errorBannerMessage = health.backendError ?? health.databaseError

  return (
    <section
      aria-label="System connection status"
      className="rounded-2xl border border-slate-200/90 bg-white p-4 sm:p-5 shadow-2xs"
    >
      <div className="flex items-center justify-between gap-2">
        <div>
          <h2 className="text-base font-semibold text-navy-900">
            System Connection
          </h2>
          <p className="text-xs text-slate-500">
            Live FastAPI &amp; PostgreSQL status
          </p>
        </div>

        <button
          type="button"
          onClick={() => void checkNow()}
          disabled={isLoading}
          aria-label="Retry system connection"
          className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 text-xs font-medium text-slate-700 hover:bg-slate-50 hover:text-navy-900 disabled:opacity-60 transition-colors cursor-pointer"
        >
          <RotateCw
            className={cn('h-3.5 w-3.5 text-brand-600', isLoading && 'animate-spin')}
            aria-hidden="true"
          />
          <span>{isLoading ? 'Checking' : 'Retry'}</span>
        </button>
      </div>

      <div className="mt-3.5 space-y-2.5">
        {/* Backend API Status */}
        <div className="flex items-center justify-between gap-3 rounded-xl border border-slate-100 bg-slate-50/70 px-3 py-2.5">
          <div className="flex items-center gap-2.5 min-w-0">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-slate-200 bg-white text-brand-600">
              <Server className="h-4 w-4" aria-hidden="true" />
            </div>
            <div className="min-w-0">
              <p className="truncate text-xs font-semibold text-navy-900">
                {health.apiName ?? 'Backend API'}
              </p>
              <p className="truncate text-[11px] text-slate-500">
                {health.apiVersion
                  ? `v${health.apiVersion} · ${health.environment ?? 'active'}`
                  : 'FastAPI runtime'}
              </p>
            </div>
          </div>

          <Badge variant={backendBadge.variant} dot className="shrink-0">
            {backendBadge.label}
          </Badge>
        </div>

        {/* PostgreSQL Database Status */}
        <div className="flex items-center justify-between gap-3 rounded-xl border border-slate-100 bg-slate-50/70 px-3 py-2.5">
          <div className="flex items-center gap-2.5 min-w-0">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-slate-200 bg-white text-brand-600">
              <Database className="h-4 w-4" aria-hidden="true" />
            </div>
            <div className="min-w-0">
              <p className="truncate text-xs font-semibold text-navy-900">
                PostgreSQL Database
              </p>
              <p className="truncate text-[11px] text-slate-500">
                Primary relational store
              </p>
            </div>
          </div>

          <Badge variant={databaseBadge.variant} dot className="shrink-0">
            {databaseBadge.label}
          </Badge>
        </div>
      </div>

      {errorBannerMessage && !isLoading && (
        <Alert
          variant={health.backendStatus === 'unavailable' ? 'error' : 'warning'}
          className="mt-3"
        >
          {errorBannerMessage}
        </Alert>
      )}

      <div className="mt-3 flex items-center justify-between border-t border-slate-100 pt-2.5 text-[11px] text-slate-400">
        <span className="inline-flex items-center gap-1">
          <Clock className="h-3 w-3" aria-hidden="true" />
          Last checked
        </span>
        <span className="font-mono tabular-nums text-slate-500">
          {health.lastCheckedAt ?? (isLoading ? 'Checking...' : '—')}
        </span>
      </div>
    </section>
  )
}
