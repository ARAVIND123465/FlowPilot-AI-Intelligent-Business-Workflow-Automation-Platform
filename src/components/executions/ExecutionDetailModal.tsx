import {
  CheckCircle2,
  XCircle,
  Loader2,
  Clock,
  RotateCw,
  AlertTriangle,
} from 'lucide-react'
import { Modal } from '../ui/Modal'
import { Badge, type BadgeVariant } from '../ui/Badge'
import { Button } from '../ui/Button'
import { Alert } from '../ui/Alert'
import type {
  ExecutionLogRecord,
  ExecutionStepLog,
} from '../../data/mockExecutions'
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

function StepStatusIcon({ status }: { status: ExecutionStepLog['status'] }) {
  if (status === 'completed') {
    return <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" />
  }
  if (status === 'failed') {
    return <XCircle className="h-4 w-4 text-rose-600 shrink-0" />
  }
  if (status === 'running') {
    return <Loader2 className="h-4 w-4 text-brand-600 animate-spin shrink-0" />
  }
  return <Clock className="h-4 w-4 text-slate-400 shrink-0" />
}

interface ExecutionDetailModalProps {
  execution: ExecutionLogRecord | null
  onClose: () => void
  onRerun: (execution: ExecutionLogRecord) => void
}

/**
 * Detailed execution trace modal displaying run metadata, step-by-step logs,
 * and structured failure diagnostics.
 */
export function ExecutionDetailModal({
  execution,
  onClose,
  onRerun,
}: ExecutionDetailModalProps) {
  if (!execution) return null

  const badge = statusBadgeMap[execution.status]

  return (
    <Modal
      isOpen={Boolean(execution)}
      onClose={onClose}
      title={`${execution.workflowName}`}
      description={`Execution ${execution.id} · Triggered via ${execution.triggerType} (${execution.triggeredBy})`}
      size="lg"
      footer={
        <>
          <Button variant="outline" onClick={onClose}>
            Close
          </Button>
          <Button
            onClick={() => {
              onRerun(execution)
              onClose()
            }}
            leftIcon={<RotateCw className="h-3.5 w-3.5" />}
          >
            Re-run Workflow
          </Button>
        </>
      }
    >
      <div className="space-y-5">
        {/* Key Metadata Grid */}
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
          <div className="rounded-xl border border-slate-200/90 bg-slate-50/70 p-3">
            <p className="text-[11px] font-medium text-slate-500">Execution ID</p>
            <p className="mt-1 font-mono text-xs font-semibold text-navy-900">
              {execution.id}
            </p>
          </div>
          <div className="rounded-xl border border-slate-200/90 bg-slate-50/70 p-3">
            <p className="text-[11px] font-medium text-slate-500">Status</p>
            <div className="mt-1">
              <Badge variant={badge.variant} dot>
                {badge.label}
              </Badge>
            </div>
          </div>
          <div className="rounded-xl border border-slate-200/90 bg-slate-50/70 p-3">
            <p className="text-[11px] font-medium text-slate-500">
              Records Processed
            </p>
            <p className="mt-1 font-mono text-xs font-semibold text-navy-900 tabular-nums">
              {execution.recordsProcessed.toLocaleString()}
            </p>
          </div>
          <div className="rounded-xl border border-slate-200/90 bg-slate-50/70 p-3">
            <p className="text-[11px] font-medium text-slate-500">Start Time</p>
            <p className="mt-1 text-xs font-medium text-navy-900 tabular-nums">
              {execution.startTime}
            </p>
          </div>
          <div className="rounded-xl border border-slate-200/90 bg-slate-50/70 p-3">
            <p className="text-[11px] font-medium text-slate-500">
              Completion Time
            </p>
            <p className="mt-1 text-xs font-medium text-navy-900 tabular-nums">
              {execution.completionTime}
            </p>
          </div>
          <div className="rounded-xl border border-slate-200/90 bg-slate-50/70 p-3">
            <p className="text-[11px] font-medium text-slate-500">Duration</p>
            <p className="mt-1 font-mono text-xs font-semibold text-navy-900 tabular-nums">
              {execution.duration}
            </p>
          </div>
        </div>

        {/* Failure Diagnostics */}
        {execution.errorDetail && (
          <Alert
            variant="error"
            title={`${execution.errorDetail.code} · ${execution.errorDetail.failedStep}`}
          >
            <p>{execution.errorDetail.message}</p>
            <p className="mt-1.5 flex items-center gap-1.5 font-medium text-rose-950">
              <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
              Suggested fix: {execution.errorDetail.hint}
            </p>
          </Alert>
        )}

        {/* Execution Steps Timeline */}
        <div>
          <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2.5">
            Execution Steps
          </h3>
          <div className="space-y-2 max-h-64 overflow-y-auto pr-1">
            {execution.steps.map((step, index) => (
              <div
                key={step.id}
                className={cn(
                  'rounded-xl border p-3 text-xs',
                  step.status === 'failed'
                    ? 'border-rose-200 bg-rose-50/40'
                    : step.status === 'running'
                      ? 'border-brand-200 bg-brand-50/40'
                      : 'border-slate-200/90 bg-white',
                )}
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2 min-w-0">
                    <StepStatusIcon status={step.status} />
                    <span className="font-semibold text-navy-900 truncate">
                      {index + 1}. {step.name}
                    </span>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <span className="font-mono text-[11px] text-slate-500 tabular-nums">
                      {step.duration}
                    </span>
                    <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium uppercase text-slate-600">
                      {step.status}
                    </span>
                  </div>
                </div>
                <p className="mt-1.5 pl-6 text-slate-600 leading-relaxed">
                  {step.detail}
                </p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </Modal>
  )
}
