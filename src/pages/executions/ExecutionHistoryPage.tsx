import { useMemo, useState } from 'react'
import {
  RotateCw,
  Search,
  Filter,
  ArrowUpDown,
  Eye,
  Activity,
  CheckCircle2,
  XCircle,
  Loader2,
  Clock,
  Play,
  Webhook,
  FileSpreadsheet,
  Calendar,
} from 'lucide-react'
import { PageHeader } from '../../components/layout/PageHeader'
import { Card } from '../../components/ui/Card'
import { Button } from '../../components/ui/Button'
import { Badge, type BadgeVariant } from '../../components/ui/Badge'
import { Alert } from '../../components/ui/Alert'
import { EmptyState } from '../../components/ui/EmptyState'
import { Skeleton } from '../../components/ui/Skeleton'
import { ExecutionDetailModal } from '../../components/executions/ExecutionDetailModal'
import {
  MOCK_EXECUTIONS,
  type ExecutionLogRecord,
  type TriggerType,
} from '../../data/mockExecutions'
import {
  filterAndSortExecutions,
  type DateRangeFilter,
  type SortDirection,
} from '../../utils/executionFilters'
import type { ExecutionStatus } from '../../types'
import { cn } from '../../utils/cn'

const statusBadgeMap: Record<
  ExecutionStatus,
  { label: string; variant: BadgeVariant }
> = {
  success: { label: 'Successful', variant: 'success' },
  failed: { label: 'Failed', variant: 'error' },
  running: { label: 'Running', variant: 'brand' },
  pending: { label: 'Queued', variant: 'neutral' },
}

const triggerIconMap: Record<TriggerType, typeof Clock> = {
  Scheduled: Clock,
  Manual: Play,
  Webhook: Webhook,
  'File Upload': FileSpreadsheet,
}

export function ExecutionHistoryPage() {
  const [executions, setExecutions] = useState<ExecutionLogRecord[]>(MOCK_EXECUTIONS)
  const [referenceNow, setReferenceNow] = useState(() => Date.now())

  // Filter & Sort state
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState<'all' | ExecutionStatus>('all')
  const [triggerFilter, setTriggerFilter] = useState<'all' | TriggerType>('all')
  const [dateRange, setDateRange] = useState<DateRangeFilter>('all')
  const [sortDirection, setSortDirection] = useState<SortDirection>('newest')

  // UI feedback states
  const [isRefreshing, setIsRefreshing] = useState(false)
  const [selectedExecution, setSelectedExecution] =
    useState<ExecutionLogRecord | null>(null)
  const [statusBanner, setStatusBanner] = useState<string | null>(null)

  const summaryCounts = useMemo(() => {
    const total = executions.length
    const successful = executions.filter((e) => e.status === 'success').length
    const failed = executions.filter((e) => e.status === 'failed').length
    const running = executions.filter((e) => e.status === 'running').length
    return { total, successful, failed, running }
  }, [executions])

  const visibleExecutions = useMemo(
    () =>
      filterAndSortExecutions(
        executions,
        {
          search,
          status: statusFilter,
          triggerType: triggerFilter,
          dateRange,
          sortDirection,
        },
        referenceNow,
      ),
    [executions, search, statusFilter, triggerFilter, dateRange, sortDirection, referenceNow],
  )

  const hasActiveFilters =
    search.trim() !== '' ||
    statusFilter !== 'all' ||
    triggerFilter !== 'all' ||
    dateRange !== 'all'

  const resetFilters = () => {
    setSearch('')
    setStatusFilter('all')
    setTriggerFilter('all')
    setDateRange('all')
    setSortDirection('newest')
  }

  const handleRefresh = () => {
    setIsRefreshing(true)
    window.setTimeout(() => {
      setReferenceNow(Date.now())
      setIsRefreshing(false)
    }, 500)
  }

  const handleRerun = (target: ExecutionLogRecord) => {
    const nowMs = Date.now()
    setReferenceNow(nowMs)
    setExecutions((prev) =>
      prev.map((item) =>
        item.id === target.id
          ? {
              ...item,
              status: 'running',
              startTimestamp: nowMs,
              startTime: 'Just now',
              completionTime: 'In progress...',
              duration: '0.8s',
              errorDetail: undefined,
            }
          : item,
      ),
    )
    setStatusBanner(
      `Re-run triggered for ${target.workflowName} (${target.id}).`,
    )
  }

  const summaryCards = [
    {
      label: 'Total Executions',
      value: summaryCounts.total,
      caption: 'Recorded runs in workspace',
      icon: Activity,
      tone: 'bg-slate-100 text-navy-900 border-slate-200',
      filterTarget: 'all' as const,
    },
    {
      label: 'Successful',
      value: summaryCounts.successful,
      caption: 'Completed without errors',
      icon: CheckCircle2,
      tone: 'bg-emerald-50 text-emerald-600 border-emerald-200/80',
      filterTarget: 'success' as const,
    },
    {
      label: 'Failed',
      value: summaryCounts.failed,
      caption: 'Requires inspection or retry',
      icon: XCircle,
      tone: 'bg-rose-50 text-rose-600 border-rose-200/80',
      filterTarget: 'failed' as const,
    },
    {
      label: 'Running',
      value: summaryCounts.running,
      caption: 'Active worker pipelines',
      icon: Loader2,
      tone: 'bg-brand-50 text-brand-600 border-brand-200/80',
      filterTarget: 'running' as const,
    },
  ]

  return (
    <div className="space-y-6">
      <PageHeader
        title="Execution History"
        description="Track, monitor, and review your business workflow executions."
        actions={
          <Button
            variant="outline"
            size="md"
            onClick={handleRefresh}
            isLoading={isRefreshing}
            loadingText="Refreshing..."
            leftIcon={<RotateCw className="h-4 w-4" />}
          >
            Refresh
          </Button>
        }
      />

      {statusBanner && (
        <Alert
          variant="info"
          title="Execution update"
          onDismiss={() => setStatusBanner(null)}
        >
          {statusBanner}
        </Alert>
      )}

      {/* Four Summary Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {summaryCards.map((card) => {
          const Icon = card.icon
          const isActiveFilter =
            card.filterTarget !== 'all' && statusFilter === card.filterTarget
          return (
            <button
              key={card.label}
              type="button"
              onClick={() =>
                setStatusFilter((prev) =>
                  prev === card.filterTarget ? 'all' : card.filterTarget,
                )
              }
              className={cn(
                'flex items-start justify-between gap-3 rounded-2xl border bg-white p-5 text-left shadow-2xs transition-all duration-150 cursor-pointer',
                isActiveFilter
                  ? 'border-brand-400 ring-2 ring-brand-500/15'
                  : 'border-slate-200/90 hover:border-slate-300 hover:shadow-xs',
              )}
            >
              <div>
                <p className="text-xs font-medium text-slate-500">{card.label}</p>
                <p className="mt-2 text-2xl font-semibold tracking-tight text-navy-900 tabular-nums">
                  {card.value}
                </p>
                <p className="mt-1 text-[11px] text-slate-400">{card.caption}</p>
              </div>
              <div
                className={cn(
                  'flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border',
                  card.tone,
                )}
              >
                <Icon
                  className={cn(
                    'h-5 w-5',
                    card.label === 'Running' && 'animate-spin',
                  )}
                  aria-hidden="true"
                />
              </div>
            </button>
          )
        })}
      </div>

      {/* Search, Filters & Table */}
      <Card className="rounded-2xl border-slate-200/90 shadow-2xs overflow-hidden">
        {/* Filter Toolbar */}
        <div className="border-b border-slate-100 px-5 py-4 space-y-3">
          <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
            {/* Search input */}
            <div className="relative flex-1 max-w-md">
              <Search
                className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400"
                aria-hidden="true"
              />
              <input
                type="search"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search by execution ID or workflow name..."
                aria-label="Search executions"
                className="h-9 w-full rounded-lg border border-slate-200 bg-slate-50/70 pl-9 pr-3 text-xs sm:text-sm text-slate-900 placeholder:text-slate-400 focus:border-brand-500 focus:bg-white focus:outline-none focus:ring-4 focus:ring-brand-500/15"
              />
            </div>

            {/* Filter Selects & Sort */}
            <div className="flex flex-wrap items-center gap-2">
              <div className="relative inline-flex items-center">
                <Filter
                  className="pointer-events-none absolute left-2.5 h-3.5 w-3.5 text-slate-400"
                  aria-hidden="true"
                />
                <select
                  aria-label="Filter by execution status"
                  value={statusFilter}
                  onChange={(e) =>
                    setStatusFilter(e.target.value as 'all' | ExecutionStatus)
                  }
                  className="h-9 rounded-lg border border-slate-200 bg-white pl-8 pr-3 text-xs font-medium text-slate-700 focus:border-brand-500 focus:outline-none cursor-pointer"
                >
                  <option value="all">All statuses</option>
                  <option value="success">Successful</option>
                  <option value="failed">Failed</option>
                  <option value="running">Running</option>
                  <option value="pending">Queued</option>
                </select>
              </div>

              <select
                aria-label="Filter by trigger type"
                value={triggerFilter}
                onChange={(e) =>
                  setTriggerFilter(e.target.value as 'all' | TriggerType)
                }
                className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-xs font-medium text-slate-700 focus:border-brand-500 focus:outline-none cursor-pointer"
              >
                <option value="all">All triggers</option>
                <option value="Scheduled">Scheduled</option>
                <option value="Manual">Manual</option>
                <option value="Webhook">Webhook</option>
                <option value="File Upload">File Upload</option>
              </select>

              <div className="relative inline-flex items-center">
                <Calendar
                  className="pointer-events-none absolute left-2.5 h-3.5 w-3.5 text-slate-400"
                  aria-hidden="true"
                />
                <select
                  aria-label="Filter by date range"
                  value={dateRange}
                  onChange={(e) => setDateRange(e.target.value as DateRangeFilter)}
                  className="h-9 rounded-lg border border-slate-200 bg-white pl-8 pr-3 text-xs font-medium text-slate-700 focus:border-brand-500 focus:outline-none cursor-pointer"
                >
                  <option value="all">All dates</option>
                  <option value="24h">Last 24 hours</option>
                  <option value="7d">Last 7 days</option>
                  <option value="30d">Last 30 days</option>
                </select>
              </div>

              <button
                type="button"
                onClick={() =>
                  setSortDirection((prev) =>
                    prev === 'newest' ? 'oldest' : 'newest',
                  )
                }
                className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 text-xs font-medium text-slate-700 hover:bg-slate-50 transition-colors cursor-pointer"
              >
                <ArrowUpDown className="h-3.5 w-3.5 text-slate-400" />
                <span>
                  Start time: {sortDirection === 'newest' ? 'Newest' : 'Oldest'}
                </span>
              </button>

              {hasActiveFilters && (
                <Button variant="ghost" size="sm" onClick={resetFilters}>
                  Reset
                </Button>
              )}
            </div>
          </div>

          <div className="flex items-center justify-between text-xs text-slate-500">
            <span>
              Showing <strong className="text-navy-900">{visibleExecutions.length}</strong>{' '}
              of {executions.length} executions
            </span>
          </div>
        </div>

        {/* Table Body / Loading / Empty States */}
        {isRefreshing ? (
          <div className="p-6 space-y-3">
            {[1, 2, 3, 4, 5].map((row) => (
              <div key={row} className="flex items-center justify-between gap-4">
                <Skeleton className="h-5 w-20" />
                <Skeleton className="h-5 w-48" />
                <Skeleton className="h-5 w-24" />
                <Skeleton className="h-5 w-20" />
                <Skeleton className="h-5 w-16" />
                <Skeleton className="h-5 w-32" />
              </div>
            ))}
          </div>
        ) : visibleExecutions.length === 0 ? (
          <div className="p-8">
            <EmptyState
              title="No matching executions"
              description="No workflow runs matched your search or filter combination. Try clearing filters to view all runs."
              action={
                <Button variant="outline" size="sm" onClick={resetFilters}>
                  Reset all filters
                </Button>
              }
            />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-100 bg-slate-50/70 text-[11px] font-medium uppercase tracking-wider text-slate-400">
                  <th className="py-3 pl-6 pr-3">Execution ID</th>
                  <th className="py-3 px-3">Workflow Name</th>
                  <th className="py-3 px-3">Trigger Type</th>
                  <th className="py-3 px-3">Status</th>
                  <th className="py-3 px-3">Records Processed</th>
                  <th className="py-3 px-3">Start Time</th>
                  <th className="py-3 px-3">Duration</th>
                  <th className="py-3 pl-3 pr-6 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-xs">
                {visibleExecutions.map((run) => {
                  const badge = statusBadgeMap[run.status]
                  const TriggerIcon = triggerIconMap[run.triggerType]

                  return (
                    <tr
                      key={run.id}
                      className="transition-colors hover:bg-slate-50/80"
                    >
                      <td className="py-3.5 pl-6 pr-3 font-mono font-semibold text-navy-900 whitespace-nowrap">
                        {run.id}
                      </td>
                      <td className="py-3.5 px-3">
                        <p className="font-semibold text-navy-900">
                          {run.workflowName}
                        </p>
                        <p className="text-[11px] text-slate-400 truncate max-w-[230px]">
                          {run.triggeredBy}
                        </p>
                      </td>
                      <td className="py-3.5 px-3 whitespace-nowrap">
                        <span className="inline-flex items-center gap-1.5 rounded-md border border-slate-200 bg-slate-50 px-2 py-1 text-[11px] font-medium text-slate-700">
                          <TriggerIcon
                            className="h-3 w-3 text-slate-500"
                            aria-hidden="true"
                          />
                          {run.triggerType}
                        </span>
                      </td>
                      <td className="py-3.5 px-3 whitespace-nowrap">
                        <Badge variant={badge.variant} dot>
                          {badge.label}
                        </Badge>
                      </td>
                      <td className="py-3.5 px-3 font-mono text-slate-700 tabular-nums">
                        {run.recordsProcessed.toLocaleString()}
                      </td>
                      <td className="py-3.5 px-3 text-slate-600 whitespace-nowrap tabular-nums">
                        {run.startTime}
                      </td>
                      <td className="py-3.5 px-3 font-mono text-slate-700 whitespace-nowrap tabular-nums">
                        {run.duration}
                      </td>
                      <td className="py-3.5 pl-3 pr-6 text-right whitespace-nowrap">
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => setSelectedExecution(run)}
                          leftIcon={<Eye className="h-3.5 w-3.5 text-brand-600" />}
                        >
                          View Details
                        </Button>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <ExecutionDetailModal
        execution={selectedExecution}
        onClose={() => setSelectedExecution(null)}
        onRerun={handleRerun}
      />
    </div>
  )
}
