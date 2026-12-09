import { Pencil, Clock, TrendingUp, Zap } from 'lucide-react'
import { Modal } from '../ui/Modal'
import { Badge, type BadgeVariant } from '../ui/Badge'
import { Button } from '../ui/Button'
import type { WorkflowRecord, WorkflowStatus } from '../../data/mockWorkflows'

const statusBadgeMap: Record<WorkflowStatus, BadgeVariant> = {
  Active: 'success',
  Draft: 'neutral',
  Paused: 'warning',
}

interface WorkflowDetailModalProps {
  workflow: WorkflowRecord | null
  onClose: () => void
  onEdit: (workflow: WorkflowRecord) => void
}

/**
 * Workflow details modal presenting metadata, last execution summary,
 * success rate, and a vertical timeline of sample workflow steps.
 */
export function WorkflowDetailModal({
  workflow,
  onClose,
  onEdit,
}: WorkflowDetailModalProps) {
  if (!workflow) return null

  return (
    <Modal
      isOpen={Boolean(workflow)}
      onClose={onClose}
      title={workflow.name}
      description={workflow.description}
      size="lg"
      footer={
        <>
          <Button variant="outline" onClick={onClose}>
            Close
          </Button>
          <Button
            onClick={() => {
              onClose()
              onEdit(workflow)
            }}
            leftIcon={<Pencil className="h-3.5 w-3.5" />}
          >
            Edit Workflow
          </Button>
        </>
      }
    >
      <div className="space-y-5">
        {/* Key Metadata */}
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div className="rounded-xl border border-slate-200/90 bg-slate-50/70 p-3">
            <p className="text-[11px] font-medium text-slate-500">Status</p>
            <div className="mt-1.5">
              <Badge variant={statusBadgeMap[workflow.status]} dot>
                {workflow.status}
              </Badge>
            </div>
          </div>

          <div className="rounded-xl border border-slate-200/90 bg-slate-50/70 p-3">
            <p className="inline-flex items-center gap-1 text-[11px] font-medium text-slate-500">
              <Zap className="h-3 w-3 text-brand-600" />
              Trigger Type
            </p>
            <p className="mt-1.5 text-xs font-semibold text-navy-900">
              {workflow.trigger}
            </p>
          </div>

          <div className="rounded-xl border border-slate-200/90 bg-slate-50/70 p-3">
            <p className="inline-flex items-center gap-1 text-[11px] font-medium text-slate-500">
              <TrendingUp className="h-3 w-3 text-emerald-600" />
              Success Rate
            </p>
            <p className="mt-1.5 font-mono text-xs font-semibold text-navy-900 tabular-nums">
              {workflow.successRate !== null ? `${workflow.successRate}%` : '—'}
            </p>
          </div>

          <div className="rounded-xl border border-slate-200/90 bg-slate-50/70 p-3">
            <p className="inline-flex items-center gap-1 text-[11px] font-medium text-slate-500">
              <Clock className="h-3 w-3 text-slate-500" />
              Last Run
            </p>
            <p className="mt-1.5 text-xs font-semibold text-navy-900">
              {workflow.lastRun}
            </p>
          </div>
        </div>

        {/* Last Execution Summary */}
        <div className="rounded-xl border border-slate-200/90 bg-white px-4 py-3 text-xs">
          <p className="font-semibold text-navy-900">Last Execution Information</p>
          <p className="mt-1 text-slate-600 leading-relaxed">
            {workflow.lastRunSummary}
          </p>
        </div>

        {/* Vertical Timeline of Sample Steps */}
        <div>
          <div className="mb-3 flex items-center justify-between">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Workflow Steps (Sample Preview)
            </h3>
            <span className="text-[11px] text-slate-400">
              {workflow.steps.length} steps
            </span>
          </div>

          <ol className="relative space-y-4 pl-6">
            {workflow.steps.map((step, index) => {
              const isLast = index === workflow.steps.length - 1
              return (
                <li key={step.id} className="relative">
                  {!isLast && (
                    <span
                      className="absolute -left-[15px] top-6 bottom-[-16px] w-px bg-slate-200"
                      aria-hidden="true"
                    />
                  )}
                  <span
                    className="absolute -left-6 top-0.5 flex h-5 w-5 items-center justify-center rounded-full border border-brand-200 bg-brand-50 text-[10px] font-semibold text-brand-700"
                    aria-hidden="true"
                  >
                    {index + 1}
                  </span>
                  <div className="rounded-xl border border-slate-200/80 bg-slate-50/50 px-3.5 py-2.5">
                    <p className="text-xs font-semibold text-navy-900">
                      {step.title}
                    </p>
                    <p className="mt-0.5 text-xs text-slate-500 leading-relaxed">
                      {step.detail}
                    </p>
                  </div>
                </li>
              )
            })}
          </ol>
        </div>
      </div>
    </Modal>
  )
}
