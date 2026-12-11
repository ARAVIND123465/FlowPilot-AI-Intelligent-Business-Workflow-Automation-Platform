import { useMemo, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Sparkles,
  ArrowRight,
  Plus,
  Workflow,
  UploadCloud,
  History,
  Download,
  RotateCw,
  ArrowUpRight,
  X,
  Filter,
  Check,
} from 'lucide-react'
import { SnapshotCard } from '../../components/dashboard/SnapshotCard'
import { HeroStars } from '../../components/dashboard/HeroStars'
import { ExecutionAnalyticsPanel } from '../../components/dashboard/ExecutionAnalyticsPanel'
import { ActivityLogPanel } from '../../components/dashboard/ActivityLogPanel'
import { SystemConnectionStatus } from '../../components/system/SystemConnectionStatus'
import { Badge, type BadgeVariant } from '../../components/ui/Badge'
import { Button } from '../../components/ui/Button'
import { Modal } from '../../components/ui/Modal'
import { Alert } from '../../components/ui/Alert'
import { EmptyState } from '../../components/ui/EmptyState'
import { Skeleton } from '../../components/ui/Skeleton'
import { useWorkspace } from '../../context/workspace-context'
import {
  DASHBOARD_EXECUTIONS,
  type DashboardExecutionRow,
} from '../../data/mockDashboard'
import type { ExecutionStatus } from '../../types'
import { cn } from '../../utils/cn'

const statusBadgeMap: Record<
  ExecutionStatus,
  { label: string; variant: BadgeVariant }
> = {
  success: { label: 'Complete', variant: 'success' },
  running: { label: 'In progress', variant: 'brand' },
  failed: { label: 'Failed', variant: 'error' },
  pending: { label: 'Queued', variant: 'neutral' },
}

export function DashboardPage() {
  const navigate = useNavigate()
  const { activeWorkspace } = useWorkspace()

  // Hero Automation Prompt state
  const [promptText, setPromptText] = useState('')
  const [submittedPrompt, setSubmittedPrompt] = useState<string | null>(null)

  // Quick Create Workflow Modal
  const [isQuickCreateOpen, setIsQuickCreateOpen] = useState(false)

  // Executions Activity Table state
  const [rows, setRows] = useState<DashboardExecutionRow[]>(DASHBOARD_EXECUTIONS)
  const [selectedIds, setSelectedIds] = useState<string[]>(['EX-9481'])
  const [statusFilter, setStatusFilter] = useState<'all' | ExecutionStatus>('all')
  const [isRefreshing, setIsRefreshing] = useState(false)
  const [actionBanner, setActionBanner] = useState<string | null>(null)

  const filteredRows = useMemo(() => {
    if (statusFilter === 'all') return rows
    return rows.filter((row) => row.status === statusFilter)
  }, [rows, statusFilter])

  const allFilteredSelected =
    filteredRows.length > 0 &&
    filteredRows.every((row) => selectedIds.includes(row.id))

  const toggleSelectAll = () => {
    if (allFilteredSelected) {
      setSelectedIds([])
    } else {
      setSelectedIds(filteredRows.map((row) => row.id))
    }
  }

  const toggleRow = (id: string) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id],
    )
  }

  const handlePromptSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const trimmed = promptText.trim()
    setSubmittedPrompt(
      trimmed ||
        'When a new CSV dataset is uploaded, validate schema rules and notify Finance Ops.',
    )
  }

  const handleRefreshTable = () => {
    setIsRefreshing(true)
    window.setTimeout(() => {
      setIsRefreshing(false)
    }, 500)
  }

  const handleExportCsv = () => {
    const targetCount = selectedIds.length > 0 ? selectedIds.length : filteredRows.length
    setActionBanner(
      `Exported ${targetCount} execution record${targetCount === 1 ? '' : 's'} for ${activeWorkspace.name} as CSV.`,
    )
  }

  const handleRerunRow = (row: DashboardExecutionRow) => {
    setRows((prev) =>
      prev.map((item) =>
        item.id === row.id ? { ...item, status: 'running', timestamp: 'Just now' } : item,
      ),
    )
    setActionBanner(`Queued re-run for ${row.workflowName} (${row.id}).`)
  }

  const quickActions = [
    {
      title: 'Create Workflow',
      subtitle: 'From scratch or template',
      icon: Workflow,
      iconTone: 'bg-amber-50 text-amber-600 border-amber-200/70',
      onClick: () => setIsQuickCreateOpen(true),
    },
    {
      title: 'Upload Data',
      subtitle: 'CSV & Excel ingestion',
      icon: UploadCloud,
      iconTone: 'bg-brand-50 text-brand-600 border-brand-200/70',
      onClick: () => navigate('/upload'),
    },
    {
      title: 'Execution Logs',
      subtitle: 'Monitor runs and outcomes',
      icon: History,
      iconTone: 'bg-rose-50 text-rose-600 border-rose-200/70',
      onClick: () => navigate('/executions'),
    },
  ]

  return (
    <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
      {/* Left / Main Operational Canvas */}
      <div className="xl:col-span-8 space-y-5 min-w-0">
        {/* Hero AI Automation Prompt Banner */}
        <section
          aria-label="Create automation prompt"
          className="relative overflow-hidden rounded-2xl border border-brand-200/70 bg-hero-lavender p-5 sm:p-6 shadow-2xs"
        >
          <HeroStars />

          <div className="relative z-10 max-w-xl">
            <p className="text-xs font-medium text-slate-600">
              Welcome back, Alex <span aria-hidden="true">👋</span>
            </p>
            <h1 className="mt-1.5 text-2xl sm:text-[28px] font-semibold tracking-tight text-slate-900 leading-tight">
              Describe the <span className="text-brand-600">Automation</span>
              <br />
              You Want to Create
            </h1>
          </div>

          <form
            onSubmit={handlePromptSubmit}
            className="relative z-10 mt-5 flex items-center gap-2 rounded-full border border-white bg-white/95 p-1.5 pl-3 shadow-[0_6px_24px_-8px_rgba(124,58,237,0.16)] backdrop-blur-xs focus-within:border-brand-400 focus-within:ring-4 focus-within:ring-brand-500/15"
          >
            <Sparkles
              className="h-4 w-4 shrink-0 text-brand-500"
              aria-hidden="true"
            />
            <input
              type="text"
              value={promptText}
              onChange={(e) => setPromptText(e.target.value)}
              placeholder="Example: When a new record is created, process the data and notify the team"
              aria-label="Describe the automation you want to create"
              className="h-8 flex-1 min-w-0 bg-transparent text-xs sm:text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none"
            />
            <button
              type="submit"
              aria-label="Draft workflow"
              className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-brand-600 text-white hover:bg-brand-700 transition-colors cursor-pointer shadow-xs"
            >
              <ArrowRight className="h-4 w-4" />
            </button>
          </form>
        </section>

        {/* Get Started / Quick Actions */}
        <section aria-labelledby="quick-actions-heading" className="space-y-2.5">
          <h2
            id="quick-actions-heading"
            className="text-sm font-semibold text-slate-900"
          >
            Get Started
          </h2>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            {quickActions.map((action) => {
              const Icon = action.icon
              return (
                <button
                  key={action.title}
                  type="button"
                  onClick={action.onClick}
                  className="group flex items-center justify-between gap-3 rounded-2xl border border-slate-200/90 bg-white p-3.5 text-left shadow-2xs transition-all duration-150 hover:border-brand-300 hover:shadow-xs cursor-pointer"
                >
                  <div className="flex items-center gap-3 min-w-0">
                    <div
                      className={cn(
                        'flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border',
                        action.iconTone,
                      )}
                    >
                      <Icon className="h-4 w-4" aria-hidden="true" />
                    </div>
                    <div className="min-w-0">
                      <p className="truncate text-[13px] font-semibold text-slate-900">
                        {action.title}
                      </p>
                      <p className="truncate text-[11px] text-slate-500">
                        {action.subtitle}
                      </p>
                    </div>
                  </div>
                  <Plus
                    className="h-4 w-4 shrink-0 text-slate-400 group-hover:text-brand-600 transition-colors"
                    aria-hidden="true"
                  />
                </button>
              )
            })}
          </div>
        </section>

        {/* Quick Snapshot (4 Required KPI Metrics) */}
        <section aria-labelledby="quick-snapshot-heading" className="space-y-2.5">
          <h2
            id="quick-snapshot-heading"
            className="text-sm font-semibold text-slate-900"
          >
            Quick Snapshot
          </h2>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <SnapshotCard
              title="Total Workflows"
              subtitle="Last 7 days"
              value="42"
              badgeLabel="+4 new"
              badgeTone="brand"
              tooltipText="Total automation workflows configured in this workspace"
              visual="radial-arc"
            />
            <SnapshotCard
              title="Active Workflows"
              subtitle="Last 7 days"
              value="31"
              secondaryValue="/42"
              badgeLabel="74%"
              badgeTone="neutral"
              tooltipText="Workflows currently enabled and listening for triggers"
              visual="bars-equalizer"
            />
            <SnapshotCard
              title="Successful Executions"
              subtitle="Last 7 days"
              value="1,284"
              badgeLabel="94.2%"
              badgeTone="emerald"
              tooltipText="Completed workflow executions without errors"
              visual="tick-meter"
            />
            <SnapshotCard
              title="Failed Executions"
              subtitle="Last 7 days"
              value="28"
              badgeLabel="2.1%"
              badgeTone="rose"
              tooltipText="Executions requiring attention or retry"
              visual="stepped-blocks"
            />
          </div>
        </section>

        {/* Executions Activity Table */}
        <section
          aria-labelledby="executions-activity-heading"
          className="rounded-2xl border border-slate-200/90 bg-white shadow-2xs overflow-hidden"
        >
          <div className="flex flex-col gap-3 border-b border-slate-100 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <h2
                id="executions-activity-heading"
                className="text-base font-semibold text-slate-900"
              >
                Executions Activity
              </h2>
              <p className="text-xs text-slate-500">
                Recent automation runs across workflows and systems
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {/* Status Filter */}
              <div className="relative inline-flex items-center">
                <Filter
                  className="pointer-events-none absolute left-2.5 h-3.5 w-3.5 text-slate-400"
                  aria-hidden="true"
                />
                <select
                  aria-label="Filter executions by status"
                  value={statusFilter}
                  onChange={(e) =>
                    setStatusFilter(e.target.value as 'all' | ExecutionStatus)
                  }
                  className="h-8 rounded-lg border border-slate-200 bg-white pl-8 pr-2.5 text-xs font-medium text-slate-700 focus:border-brand-500 focus:outline-none cursor-pointer"
                >
                  <option value="all">All statuses</option>
                  <option value="running">In progress</option>
                  <option value="success">Complete</option>
                  <option value="failed">Failed</option>
                </select>
              </div>

              <Button
                variant="outline"
                size="sm"
                onClick={handleRefreshTable}
                isLoading={isRefreshing}
                leftIcon={<RotateCw className="h-3.5 w-3.5" />}
              >
                Refresh
              </Button>

              <Button
                variant="outline"
                size="sm"
                onClick={handleExportCsv}
                leftIcon={<Download className="h-3.5 w-3.5" />}
              >
                Export
              </Button>

              {selectedIds.length > 0 && (
                <button
                  type="button"
                  onClick={() => setSelectedIds([])}
                  className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-brand-50 px-2.5 text-xs font-semibold text-brand-700 hover:bg-brand-100 transition-colors cursor-pointer"
                >
                  <span>{selectedIds.length} selected</span>
                  <X className="h-3.5 w-3.5" />
                </button>
              )}
            </div>
          </div>

          {actionBanner && (
            <div className="px-5 pt-3">
              <Alert
                variant="success"
                onDismiss={() => setActionBanner(null)}
              >
                {actionBanner}
              </Alert>
            </div>
          )}

          {isRefreshing ? (
            <div className="p-5 space-y-3">
              {[1, 2, 3, 4].map((item) => (
                <div key={item} className="flex items-center justify-between gap-4">
                  <Skeleton className="h-5 w-40" />
                  <Skeleton className="h-5 w-24" />
                  <Skeleton className="h-5 w-16" />
                  <Skeleton className="h-5 w-20" />
                </div>
              ))}
            </div>
          ) : filteredRows.length === 0 ? (
            <div className="p-6">
              <EmptyState
                title="No executions match this status"
                description="Reset the status filter or trigger a workflow run to see live execution records."
                action={
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => setStatusFilter('all')}
                  >
                    Show all runs
                  </Button>
                }
              />
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-slate-100 bg-slate-50/70 text-[11px] font-medium uppercase tracking-wider text-slate-400">
                    <th className="py-2.5 pl-5 pr-2 w-10">
                      <button
                        type="button"
                        onClick={toggleSelectAll}
                        aria-label="Select all visible executions"
                        className={cn(
                          'flex h-4 w-4 items-center justify-center rounded border transition-colors cursor-pointer',
                          allFilteredSelected
                            ? 'border-brand-600 bg-brand-600 text-white'
                            : 'border-slate-300 bg-white',
                        )}
                      >
                        {allFilteredSelected && <Check className="h-3 w-3 stroke-[2.5]" />}
                      </button>
                    </th>
                    <th className="py-2.5 px-3">Automation</th>
                    <th className="py-2.5 px-3">Result</th>
                    <th className="py-2.5 px-3">Duration</th>
                    <th className="py-2.5 px-3">Trigger</th>
                    <th className="py-2.5 px-3">Timestamp</th>
                    <th className="py-2.5 pl-3 pr-5 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-xs">
                  {filteredRows.map((row) => {
                    const checked = selectedIds.includes(row.id)
                    const badge = statusBadgeMap[row.status]
                    return (
                      <tr
                        key={row.id}
                        className={cn(
                          'transition-colors hover:bg-slate-50/80',
                          checked && 'bg-brand-50/35',
                        )}
                      >
                        <td className="py-3 pl-5 pr-2">
                          <button
                            type="button"
                            onClick={() => toggleRow(row.id)}
                            aria-label={`Select execution ${row.id}`}
                            className={cn(
                              'flex h-4 w-4 items-center justify-center rounded border transition-colors cursor-pointer',
                              checked
                                ? 'border-brand-600 bg-brand-600 text-white'
                                : 'border-slate-300 bg-white hover:border-slate-400',
                            )}
                          >
                            {checked && <Check className="h-3 w-3 stroke-[2.5]" />}
                          </button>
                        </td>
                        <td className="py-3 px-3">
                          <div className="flex items-center gap-2.5">
                            <span className="font-mono text-[11px] text-slate-400">
                              {row.id}
                            </span>
                            <span className="font-medium text-slate-900">
                              {row.workflowName}
                            </span>
                          </div>
                        </td>
                        <td className="py-3 px-3">
                          <Badge variant={badge.variant} dot>
                            {badge.label}
                          </Badge>
                        </td>
                        <td className="py-3 px-3 font-mono text-slate-600 tabular-nums">
                          {row.duration}
                        </td>
                        <td className="py-3 px-3 text-slate-600">{row.trigger}</td>
                        <td className="py-3 px-3 text-slate-500 tabular-nums">
                          {row.timestamp}
                        </td>
                        <td className="py-3 pl-3 pr-5 text-right">
                          <div className="inline-flex items-center gap-1">
                            <button
                              type="button"
                              onClick={() => handleRerunRow(row)}
                              title={`Re-run ${row.workflowName}`}
                              aria-label={`Re-run ${row.id}`}
                              className="rounded-md p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700 transition-colors cursor-pointer"
                            >
                              <RotateCw className="h-3.5 w-3.5" />
                            </button>
                            <button
                              type="button"
                              onClick={() => navigate('/executions')}
                              title="Inspect execution log"
                              aria-label={`Inspect ${row.id}`}
                              className="rounded-md p-1.5 text-slate-400 hover:bg-slate-100 hover:text-brand-600 transition-colors cursor-pointer"
                            >
                              <ArrowUpRight className="h-3.5 w-3.5" />
                            </button>
                          </div>
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </div>

      {/* Right Rail: Execution Analytics + Activity Log + Live System Connection */}
      <aside className="xl:col-span-4 space-y-5 min-w-0">
        <ExecutionAnalyticsPanel />
        <ActivityLogPanel />
        <SystemConnectionStatus />
      </aside>

      {/* Draft Workflow Preview Modal (from Hero Prompt) */}
      <Modal
        isOpen={Boolean(submittedPrompt)}
        onClose={() => setSubmittedPrompt(null)}
        title="Workflow Blueprint Preview"
        description="Proposed automation outline based on your prompt (UI preview only)."
        size="md"
        footer={
          <>
            <Button variant="outline" onClick={() => setSubmittedPrompt(null)}>
              Edit prompt
            </Button>
            <Button
              onClick={() => {
                setSubmittedPrompt(null)
                setPromptText('')
                navigate('/upload')
              }}
              rightIcon={<ArrowRight className="h-4 w-4" />}
            >
              Test with Data Upload
            </Button>
          </>
        }
      >
        <div className="space-y-4">
          <div className="rounded-xl border border-brand-200 bg-brand-50/50 p-3.5 text-xs text-slate-700">
            <span className="font-semibold text-brand-700">Prompt: </span>
            {submittedPrompt}
          </div>
          <div className="space-y-2">
            {[
              { step: '1. Trigger', detail: 'Incoming CSV / Excel upload or scheduled webhook' },
              { step: '2. Validate', detail: 'Schema verification & duplicate row detection' },
              { step: '3. Route & Notify', detail: 'Push summary report to Slack & Execution History' },
            ].map((item) => (
              <div
                key={item.step}
                className="flex items-center justify-between rounded-lg border border-slate-200 bg-white px-3.5 py-2.5 text-xs"
              >
                <span className="font-semibold text-slate-900">{item.step}</span>
                <span className="text-slate-500">{item.detail}</span>
              </div>
            ))}
          </div>
        </div>
      </Modal>

      {/* Quick Create Workflow Template Modal */}
      <Modal
        isOpen={isQuickCreateOpen}
        onClose={() => setIsQuickCreateOpen(false)}
        title="Start a New Workflow"
        description="Choose a starter blueprint for your workspace."
        size="md"
        footer={
          <Button variant="outline" onClick={() => setIsQuickCreateOpen(false)}>
            Cancel
          </Button>
        }
      >
        <div className="space-y-2.5">
          {[
            {
              name: 'CSV Reconciliation Pipeline',
              desc: 'Validate uploaded spreadsheets and flag discrepancies automatically.',
              target: '/upload',
            },
            {
              name: 'Invoice Approval Routing',
              desc: 'Route high-value vendor invoices for multi-step sign-off.',
              target: '/workflows',
            },
            {
              name: 'Scheduled ERP Sync',
              desc: 'Sync daily operational metrics and record execution traces.',
              target: '/executions',
            },
          ].map((tpl) => (
            <button
              key={tpl.name}
              type="button"
              onClick={() => {
                setIsQuickCreateOpen(false)
                navigate(tpl.target)
              }}
              className="flex w-full items-center justify-between rounded-xl border border-slate-200 p-3.5 text-left hover:border-brand-300 hover:bg-brand-50/30 transition-colors cursor-pointer"
            >
              <div>
                <p className="text-sm font-semibold text-slate-900">{tpl.name}</p>
                <p className="mt-0.5 text-xs text-slate-500">{tpl.desc}</p>
              </div>
              <ArrowRight className="h-4 w-4 text-slate-400 shrink-0" />
            </button>
          ))}
        </div>
      </Modal>
    </div>
  )
}
