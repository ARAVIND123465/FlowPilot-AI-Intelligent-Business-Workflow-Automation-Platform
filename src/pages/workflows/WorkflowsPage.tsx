import { useEffect, useMemo, useRef, useState } from 'react'
import {
  Plus,
  Search,
  Filter,
  ArrowUpDown,
  Workflow as WorkflowIcon,
  CheckCircle2,
  FileEdit,
  PauseCircle,
  PlayCircle,
  MoreHorizontal,
  Eye,
  Pencil,
  Copy,
  Trash2,
  Zap,
  UploadCloud,
  Play,
  AlertTriangle,
} from 'lucide-react'
import { PageHeader } from '../../components/layout/PageHeader'
import { Card } from '../../components/ui/Card'
import { Button } from '../../components/ui/Button'
import { Badge, type BadgeVariant } from '../../components/ui/Badge'
import { Alert } from '../../components/ui/Alert'
import { Modal } from '../../components/ui/Modal'
import { EmptyState } from '../../components/ui/EmptyState'
import {
  WorkflowFormModal,
  type WorkflowFormPayload,
} from '../../components/workflows/WorkflowFormModal'
import { WorkflowDetailModal } from '../../components/workflows/WorkflowDetailModal'
import {
  DEFAULT_WORKFLOW_STEPS,
  MOCK_WORKFLOWS,
  type WorkflowRecord,
  type WorkflowStatus,
  type WorkflowTrigger,
} from '../../data/mockWorkflows'
import {
  filterAndSortWorkflows,
  type WorkflowSortBy,
} from '../../utils/workflowFilters'
import { cn } from '../../utils/cn'

const statusBadgeMap: Record<WorkflowStatus, BadgeVariant> = {
  Active: 'success',
  Draft: 'neutral',
  Paused: 'warning',
}

const triggerIconMap: Record<WorkflowTrigger, typeof Play> = {
  Manual: Play,
  'File Upload': UploadCloud,
  'New Order': Zap,
}

export function WorkflowsPage() {
  const [workflows, setWorkflows] = useState<WorkflowRecord[]>(MOCK_WORKFLOWS)

  // Search, Filters & Sort state
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState<'All' | WorkflowStatus>('All')
  const [triggerFilter, setTriggerFilter] = useState<'All' | WorkflowTrigger>('All')
  const [sortBy, setSortBy] = useState<WorkflowSortBy>('recent')

  // Action Menu & Modal states
  const [openMenuId, setOpenMenuId] = useState<string | null>(null)
  const [isCreateOpen, setIsCreateOpen] = useState(false)
  const [editingWorkflow, setEditingWorkflow] = useState<WorkflowRecord | null>(null)
  const [detailsWorkflow, setDetailsWorkflow] = useState<WorkflowRecord | null>(null)
  const [deleteTarget, setDeleteTarget] = useState<WorkflowRecord | null>(null)
  const [banner, setBanner] = useState<{
    variant: 'success' | 'info'
    text: string
  } | null>(null)

  const tableAreaRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const handleOutside = (event: MouseEvent) => {
      if (
        tableAreaRef.current &&
        !tableAreaRef.current.contains(event.target as Node)
      ) {
        setOpenMenuId(null)
      }
    }
    const handleEsc = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setOpenMenuId(null)
    }

    document.addEventListener('mousedown', handleOutside)
    window.addEventListener('keydown', handleEsc)
    return () => {
      document.removeEventListener('mousedown', handleOutside)
      window.removeEventListener('keydown', handleEsc)
    }
  }, [])

  const summary = useMemo(() => {
    return {
      total: workflows.length,
      active: workflows.filter((w) => w.status === 'Active').length,
      draft: workflows.filter((w) => w.status === 'Draft').length,
      paused: workflows.filter((w) => w.status === 'Paused').length,
    }
  }, [workflows])

  const visibleWorkflows = useMemo(
    () =>
      filterAndSortWorkflows(workflows, {
        search,
        status: statusFilter,
        trigger: triggerFilter,
        sortBy,
      }),
    [workflows, search, statusFilter, triggerFilter, sortBy],
  )

  const hasActiveFilters =
    search.trim() !== '' || statusFilter !== 'All' || triggerFilter !== 'All'

  const resetFilters = () => {
    setSearch('')
    setStatusFilter('All')
    setTriggerFilter('All')
    setSortBy('recent')
  }

  const handleCreateSubmit = (payload: WorkflowFormPayload) => {
    const nowMs = Date.now()
    const created: WorkflowRecord = {
      id: `wf-${Math.floor(200 + Math.random() * 800)}`,
      name: payload.name,
      description: payload.description,
      trigger: payload.trigger,
      status: payload.status,
      lastRun: payload.status === 'Active' ? 'Scheduled' : 'Never run',
      lastRunSummary:
        payload.status === 'Active'
          ? 'Active and listening for incoming trigger events.'
          : 'Draft created — activate when ready to process triggers.',
      successRate: payload.status === 'Active' ? 100 : null,
      lastUpdated: 'Just now',
      updatedTimestamp: nowMs,
      steps: DEFAULT_WORKFLOW_STEPS,
    }
    setWorkflows((prev) => [created, ...prev])
    setIsCreateOpen(false)
    setBanner({
      variant: 'success',
      text: `Workflow "${created.name}" created in ${created.status} status.`,
    })
  }

  const handleEditSubmit = (payload: WorkflowFormPayload) => {
    if (!editingWorkflow) return
    const nowMs = Date.now()
    const targetId = editingWorkflow.id

    setWorkflows((prev) =>
      prev.map((wf) =>
        wf.id === targetId
          ? {
              ...wf,
              name: payload.name,
              description: payload.description,
              trigger: payload.trigger,
              status: payload.status,
              lastUpdated: 'Just now',
              updatedTimestamp: nowMs,
            }
          : wf,
      ),
    )
    setEditingWorkflow(null)
    setBanner({
      variant: 'success',
      text: `Saved changes to "${payload.name}".`,
    })
  }

  const handleDuplicate = (wf: WorkflowRecord) => {
    setOpenMenuId(null)
    const nowMs = Date.now()
    const copy: WorkflowRecord = {
      ...wf,
      id: `wf-${Math.floor(200 + Math.random() * 800)}`,
      name: `${wf.name} (Copy)`,
      status: 'Draft',
      lastRun: 'Never run',
      lastRunSummary: 'Duplicated draft — activate when ready.',
      successRate: null,
      lastUpdated: 'Just now',
      updatedTimestamp: nowMs,
    }
    setWorkflows((prev) => [copy, ...prev])
    setBanner({
      variant: 'info',
      text: `Duplicated "${wf.name}" as a new Draft workflow.`,
    })
  }

  const handleTogglePauseResume = (wf: WorkflowRecord) => {
    setOpenMenuId(null)
    const nowMs = Date.now()
    const nextStatus: WorkflowStatus =
      wf.status === 'Active' ? 'Paused' : 'Active'

    setWorkflows((prev) =>
      prev.map((item) =>
        item.id === wf.id
          ? {
              ...item,
              status: nextStatus,
              lastUpdated: 'Just now',
              updatedTimestamp: nowMs,
            }
          : item,
      ),
    )
    setBanner({
      variant: 'info',
      text: `Workflow "${wf.name}" is now ${nextStatus}.`,
    })
  }

  const handleConfirmDelete = () => {
    if (!deleteTarget) return
    const deleted = deleteTarget
    setWorkflows((prev) => prev.filter((wf) => wf.id !== deleted.id))
    setDeleteTarget(null)
    setBanner({
      variant: 'info',
      text: `Deleted workflow "${deleted.name}".`,
    })
  }

  const summaryCards = [
    {
      label: 'Total Workflows',
      value: summary.total,
      caption: 'All workspace automations',
      icon: WorkflowIcon,
      tone: 'bg-slate-100 text-navy-900 border-slate-200',
      targetStatus: 'All' as const,
    },
    {
      label: 'Active Workflows',
      value: summary.active,
      caption: 'Enabled & listening',
      icon: CheckCircle2,
      tone: 'bg-emerald-50 text-emerald-600 border-emerald-200/80',
      targetStatus: 'Active' as const,
    },
    {
      label: 'Draft Workflows',
      value: summary.draft,
      caption: 'Pending activation',
      icon: FileEdit,
      tone: 'bg-brand-50 text-brand-600 border-brand-200/80',
      targetStatus: 'Draft' as const,
    },
    {
      label: 'Paused Workflows',
      value: summary.paused,
      caption: 'Temporarily halted',
      icon: PauseCircle,
      tone: 'bg-amber-50 text-amber-600 border-amber-200/80',
      targetStatus: 'Paused' as const,
    },
  ]

  return (
    <div className="space-y-6">
      <PageHeader
        title="Workflows"
        description="Create, manage, and monitor your business automation workflows."
        actions={
          <Button
            type="button"
            size="md"
            onClick={() => setIsCreateOpen(true)}
            leftIcon={<Plus className="h-4 w-4" />}
          >
            Create Workflow
          </Button>
        }
      />

      {banner && (
        <Alert
          variant={banner.variant}
          onDismiss={() => setBanner(null)}
        >
          {banner.text}
        </Alert>
      )}

      {/* Four Summary Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {summaryCards.map((card) => {
          const Icon = card.icon
          const active =
            card.targetStatus !== 'All' && statusFilter === card.targetStatus
          return (
            <button
              key={card.label}
              type="button"
              onClick={() =>
                setStatusFilter((prev) =>
                  prev === card.targetStatus ? 'All' : card.targetStatus,
                )
              }
              className={cn(
                'flex items-start justify-between gap-3 rounded-2xl border bg-white p-5 text-left shadow-2xs transition-all duration-150 cursor-pointer',
                active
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
                <Icon className="h-5 w-5" aria-hidden="true" />
              </div>
            </button>
          )
        })}
      </div>

      {/* Search, Filters & Workflows Table */}
      <div ref={tableAreaRef}>
        <Card className="rounded-2xl border-slate-200/90 shadow-2xs overflow-visible">
        <div className="border-b border-slate-100 px-5 py-4 space-y-3">
          <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
            <div className="relative flex-1 max-w-md">
              <Search
                className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400"
                aria-hidden="true"
              />
              <input
                type="search"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search workflows by name..."
                aria-label="Search workflows"
                className="h-9 w-full rounded-lg border border-slate-200 bg-slate-50/70 pl-9 pr-3 text-xs sm:text-sm text-slate-900 placeholder:text-slate-400 focus:border-brand-500 focus:bg-white focus:outline-none focus:ring-4 focus:ring-brand-500/15"
              />
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <div className="relative inline-flex items-center">
                <Filter
                  className="pointer-events-none absolute left-2.5 h-3.5 w-3.5 text-slate-400"
                  aria-hidden="true"
                />
                <select
                  aria-label="Filter by workflow status"
                  value={statusFilter}
                  onChange={(e) =>
                    setStatusFilter(e.target.value as 'All' | WorkflowStatus)
                  }
                  className="h-9 rounded-lg border border-slate-200 bg-white pl-8 pr-3 text-xs font-medium text-slate-700 focus:border-brand-500 focus:outline-none cursor-pointer"
                >
                  <option value="All">Status: All</option>
                  <option value="Active">Active</option>
                  <option value="Draft">Draft</option>
                  <option value="Paused">Paused</option>
                </select>
              </div>

              <select
                aria-label="Filter by trigger type"
                value={triggerFilter}
                onChange={(e) =>
                  setTriggerFilter(e.target.value as 'All' | WorkflowTrigger)
                }
                className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-xs font-medium text-slate-700 focus:border-brand-500 focus:outline-none cursor-pointer"
              >
                <option value="All">Trigger: All</option>
                <option value="Manual">Manual</option>
                <option value="File Upload">File Upload</option>
                <option value="New Order">New Order</option>
              </select>

              <div className="relative inline-flex items-center">
                <ArrowUpDown
                  className="pointer-events-none absolute left-2.5 h-3.5 w-3.5 text-slate-400"
                  aria-hidden="true"
                />
                <select
                  aria-label="Sort workflows"
                  value={sortBy}
                  onChange={(e) => setSortBy(e.target.value as WorkflowSortBy)}
                  className="h-9 rounded-lg border border-slate-200 bg-white pl-8 pr-3 text-xs font-medium text-slate-700 focus:border-brand-500 focus:outline-none cursor-pointer"
                >
                  <option value="recent">Sort: Recently updated</option>
                  <option value="name">Sort: Workflow name</option>
                </select>
              </div>

              {hasActiveFilters && (
                <Button variant="ghost" size="sm" onClick={resetFilters}>
                  Reset
                </Button>
              )}
            </div>
          </div>

          <p className="text-xs text-slate-500">
            Showing <strong className="text-navy-900">{visibleWorkflows.length}</strong>{' '}
            of {workflows.length} workflows
          </p>
        </div>

        {visibleWorkflows.length === 0 ? (
          <div className="p-8">
            <EmptyState
              title="No matching workflows"
              description="No workflows matched your search or filter selections. Reset filters or create a new workflow."
              action={
                <div className="flex items-center gap-2">
                  <Button variant="outline" size="sm" onClick={resetFilters}>
                    Reset filters
                  </Button>
                  <Button
                    size="sm"
                    onClick={() => setIsCreateOpen(true)}
                    leftIcon={<Plus className="h-3.5 w-3.5" />}
                  >
                    Create Workflow
                  </Button>
                </div>
              }
            />
          </div>
        ) : (
          <div className="overflow-x-auto min-h-[240px]">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-100 bg-slate-50/70 text-[11px] font-medium uppercase tracking-wider text-slate-400">
                  <th className="py-3 pl-6 pr-3">Workflow Name</th>
                  <th className="py-3 px-3">Description</th>
                  <th className="py-3 px-3">Trigger</th>
                  <th className="py-3 px-3">Last Run</th>
                  <th className="py-3 px-3">Status</th>
                  <th className="py-3 px-3">Success Rate</th>
                  <th className="py-3 px-3">Last Updated</th>
                  <th className="py-3 pl-3 pr-6 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-xs">
                {visibleWorkflows.map((wf, index) => {
                  const TriggerIcon = triggerIconMap[wf.trigger]
                  const isMenuOpen = openMenuId === wf.id
                  const openUpward =
                    visibleWorkflows.length > 2 &&
                    index >= visibleWorkflows.length - 2

                  return (
                    <tr
                      key={wf.id}
                      className="transition-colors hover:bg-slate-50/80"
                    >
                      <td className="py-3.5 pl-6 pr-3 whitespace-nowrap">
                        <button
                          type="button"
                          onClick={() => setDetailsWorkflow(wf)}
                          className="font-semibold text-navy-900 hover:text-brand-600 transition-colors text-left cursor-pointer"
                        >
                          {wf.name}
                        </button>
                      </td>
                      <td className="py-3.5 px-3 max-w-[260px]">
                        <p className="truncate text-slate-600" title={wf.description}>
                          {wf.description}
                        </p>
                      </td>
                      <td className="py-3.5 px-3 whitespace-nowrap">
                        <span className="inline-flex items-center gap-1.5 rounded-md border border-slate-200 bg-slate-50 px-2 py-1 text-[11px] font-medium text-slate-700">
                          <TriggerIcon
                            className="h-3 w-3 text-slate-500"
                            aria-hidden="true"
                          />
                          {wf.trigger}
                        </span>
                      </td>
                      <td className="py-3.5 px-3 text-slate-600 whitespace-nowrap">
                        {wf.lastRun}
                      </td>
                      <td className="py-3.5 px-3 whitespace-nowrap">
                        <Badge variant={statusBadgeMap[wf.status]} dot>
                          {wf.status}
                        </Badge>
                      </td>
                      <td className="py-3.5 px-3 font-mono text-slate-700 tabular-nums whitespace-nowrap">
                        {wf.successRate !== null ? `${wf.successRate}%` : '—'}
                      </td>
                      <td className="py-3.5 px-3 text-slate-500 whitespace-nowrap">
                        {wf.lastUpdated}
                      </td>
                      <td className="py-3.5 pl-3 pr-6 text-right whitespace-nowrap relative">
                        <button
                          type="button"
                          onClick={() =>
                            setOpenMenuId((prev) => (prev === wf.id ? null : wf.id))
                          }
                          aria-label={`Actions for ${wf.name}`}
                          aria-expanded={isMenuOpen}
                          className={cn(
                            'inline-flex h-8 w-8 items-center justify-center rounded-lg border transition-colors cursor-pointer',
                            isMenuOpen
                              ? 'border-brand-300 bg-brand-50 text-brand-700'
                              : 'border-slate-200 bg-white text-slate-500 hover:bg-slate-50 hover:text-navy-900',
                          )}
                        >
                          <MoreHorizontal className="h-4 w-4" />
                        </button>

                        {isMenuOpen && (
                          <div
                            role="menu"
                            className={cn(
                              'absolute right-6 z-30 w-44 rounded-xl border border-slate-200 bg-white p-1.5 shadow-lg text-left',
                              openUpward ? 'bottom-12' : 'top-12',
                            )}
                          >
                            <button
                              type="button"
                              role="menuitem"
                              onClick={() => {
                                setOpenMenuId(null)
                                setDetailsWorkflow(wf)
                              }}
                              className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 hover:text-navy-900 cursor-pointer"
                            >
                              <Eye className="h-3.5 w-3.5 text-slate-400" />
                              View Details
                            </button>

                            <button
                              type="button"
                              role="menuitem"
                              onClick={() => {
                                setOpenMenuId(null)
                                setEditingWorkflow(wf)
                              }}
                              className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 hover:text-navy-900 cursor-pointer"
                            >
                              <Pencil className="h-3.5 w-3.5 text-slate-400" />
                              Edit
                            </button>

                            <button
                              type="button"
                              role="menuitem"
                              onClick={() => handleDuplicate(wf)}
                              className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 hover:text-navy-900 cursor-pointer"
                            >
                              <Copy className="h-3.5 w-3.5 text-slate-400" />
                              Duplicate
                            </button>

                            <button
                              type="button"
                              role="menuitem"
                              onClick={() => handleTogglePauseResume(wf)}
                              className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 hover:text-navy-900 cursor-pointer"
                            >
                              {wf.status === 'Active' ? (
                                <>
                                  <PauseCircle className="h-3.5 w-3.5 text-amber-500" />
                                  Pause
                                </>
                              ) : (
                                <>
                                  <PlayCircle className="h-3.5 w-3.5 text-emerald-600" />
                                  Resume
                                </>
                              )}
                            </button>

                            <div className="my-1 border-t border-slate-100" />

                            <button
                              type="button"
                              role="menuitem"
                              onClick={() => {
                                setOpenMenuId(null)
                                setDeleteTarget(wf)
                              }}
                              className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-xs font-medium text-rose-600 hover:bg-rose-50 cursor-pointer"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                              Delete
                            </button>
                          </div>
                        )}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
        </Card>
      </div>

      {/* Create Workflow Modal */}
      {isCreateOpen && (
        <WorkflowFormModal
          key="create-workflow"
          isOpen={isCreateOpen}
          mode="create"
          onClose={() => setIsCreateOpen(false)}
          onSubmit={handleCreateSubmit}
        />
      )}

      {/* Edit Workflow Modal */}
      {editingWorkflow && (
        <WorkflowFormModal
          key={editingWorkflow.id}
          isOpen={Boolean(editingWorkflow)}
          mode="edit"
          initialWorkflow={editingWorkflow}
          onClose={() => setEditingWorkflow(null)}
          onSubmit={handleEditSubmit}
        />
      )}

      {/* Workflow Details Modal */}
      <WorkflowDetailModal
        workflow={detailsWorkflow}
        onClose={() => setDetailsWorkflow(null)}
        onEdit={(wf) => setEditingWorkflow(wf)}
      />

      {/* Delete Confirmation Modal */}
      <Modal
        isOpen={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        title="Delete Workflow"
        description="This will remove the workflow from your workspace configuration."
        size="sm"
        footer={
          <>
            <Button variant="outline" onClick={() => setDeleteTarget(null)}>
              Cancel
            </Button>
            <Button variant="danger" onClick={handleConfirmDelete}>
              Confirm Delete
            </Button>
          </>
        }
      >
        {deleteTarget && (
          <div className="flex items-start gap-3 rounded-xl border border-rose-200 bg-rose-50/70 p-4 text-xs text-rose-900">
            <AlertTriangle className="h-5 w-5 text-rose-600 shrink-0 mt-0.5" />
            <div>
              <p className="font-semibold">
                Delete &ldquo;{deleteTarget.name}&rdquo;?
              </p>
              <p className="mt-1 leading-relaxed text-rose-800/90">
                Triggered via <strong>{deleteTarget.trigger}</strong> ({deleteTarget.status}).
                Historical execution logs will remain readable in Execution History.
              </p>
            </div>
          </div>
        )}
      </Modal>
    </div>
  )
}
