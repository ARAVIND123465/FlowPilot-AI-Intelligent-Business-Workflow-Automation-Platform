import {
  FileSpreadsheet,
  RotateCw,
  CheckCircle2,
  AlertCircle,
  Workflow,
  User,
  Calendar,
  Hash,
} from 'lucide-react'
import { Modal } from '../ui/Modal'
import { Badge, type BadgeVariant } from '../ui/Badge'
import { Button } from '../ui/Button'
import { Alert } from '../ui/Alert'
import type {
  WorkspaceFileRecord,
  WorkspaceFileStatus,
} from '../../data/mockFiles'

const statusBadgeMap: Record<
  WorkspaceFileStatus,
  { label: string; variant: BadgeVariant }
> = {
  Processed: { label: 'Processed', variant: 'success' },
  Processing: { label: 'Processing', variant: 'brand' },
  Failed: { label: 'Failed', variant: 'error' },
}

interface FileDetailModalProps {
  file: WorkspaceFileRecord | null
  onClose: () => void
  onReprocess: (file: WorkspaceFileRecord) => void
}

/**
 * Detailed file inspection modal presenting file metadata, related workflow,
 * record counts, processing summary, and validation errors.
 */
export function FileDetailModal({
  file,
  onClose,
  onReprocess,
}: FileDetailModalProps) {
  if (!file) return null

  const badge = statusBadgeMap[file.status]

  return (
    <Modal
      isOpen={Boolean(file)}
      onClose={onClose}
      title={file.name}
      description={`${file.fileType} · ${file.fileSize} · Uploaded ${file.uploadDate}`}
      size="lg"
      footer={
        <>
          <Button variant="outline" onClick={onClose}>
            Close
          </Button>
          <Button
            onClick={() => {
              onClose()
              onReprocess(file)
            }}
            leftIcon={<RotateCw className="h-3.5 w-3.5" />}
          >
            Reprocess File
          </Button>
        </>
      }
    >
      <div className="space-y-5">
        {/* Metadata Grid */}
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
          <div className="rounded-xl border border-slate-200/90 bg-slate-50/70 p-3">
            <p className="inline-flex items-center gap-1 text-[11px] font-medium text-slate-500">
              <FileSpreadsheet className="h-3 w-3 text-brand-600" />
              Type &amp; Size
            </p>
            <p className="mt-1 text-xs font-semibold text-navy-900">
              {file.fileType} · {file.fileSize}
            </p>
          </div>

          <div className="rounded-xl border border-slate-200/90 bg-slate-50/70 p-3">
            <p className="text-[11px] font-medium text-slate-500">
              Processing Status
            </p>
            <div className="mt-1">
              <Badge variant={badge.variant} dot>
                {badge.label}
              </Badge>
            </div>
          </div>

          <div className="rounded-xl border border-slate-200/90 bg-slate-50/70 p-3">
            <p className="inline-flex items-center gap-1 text-[11px] font-medium text-slate-500">
              <Hash className="h-3 w-3 text-brand-600" />
              Number of Records
            </p>
            <p className="mt-1 font-mono text-xs font-semibold text-navy-900 tabular-nums">
              {file.recordCount.toLocaleString()}
            </p>
          </div>

          <div className="rounded-xl border border-slate-200/90 bg-slate-50/70 p-3">
            <p className="inline-flex items-center gap-1 text-[11px] font-medium text-slate-500">
              <User className="h-3 w-3 text-slate-500" />
              Uploaded By
            </p>
            <p className="mt-1 text-xs font-semibold text-navy-900">
              {file.uploadedBy}
            </p>
          </div>

          <div className="rounded-xl border border-slate-200/90 bg-slate-50/70 p-3">
            <p className="inline-flex items-center gap-1 text-[11px] font-medium text-slate-500">
              <Calendar className="h-3 w-3 text-slate-500" />
              Upload Date
            </p>
            <p className="mt-1 text-xs font-semibold text-navy-900">
              {file.uploadDate}
            </p>
          </div>

          <div className="rounded-xl border border-slate-200/90 bg-slate-50/70 p-3">
            <p className="inline-flex items-center gap-1 text-[11px] font-medium text-slate-500">
              <Workflow className="h-3 w-3 text-brand-600" />
              Related Workflow
            </p>
            <p className="mt-1 truncate text-xs font-semibold text-navy-900">
              {file.relatedWorkflow}
            </p>
          </div>
        </div>

        {/* Processing Summary */}
        <div className="rounded-xl border border-slate-200/90 bg-white p-4 text-xs">
          <p className="font-semibold text-navy-900">Processing Summary</p>
          <p className="mt-1.5 leading-relaxed text-slate-600">
            {file.processingSummary}
          </p>
        </div>

        {/* Validation Errors / Verification State */}
        {file.validationErrors.length > 0 ? (
          <Alert
            variant="error"
            title={`Validation Errors (${file.validationErrors.length})`}
          >
            <ul className="mt-1.5 space-y-1.5">
              {file.validationErrors.map((err) => (
                <li key={err} className="flex items-start gap-1.5">
                  <AlertCircle className="h-3.5 w-3.5 shrink-0 mt-0.5 text-rose-600" />
                  <span>{err}</span>
                </li>
              ))}
            </ul>
          </Alert>
        ) : (
          <div className="flex items-center gap-2.5 rounded-xl border border-emerald-200 bg-emerald-50/70 px-4 py-3 text-xs text-emerald-900">
            <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" />
            <span>
              No schema or record validation errors detected for this file.
            </span>
          </div>
        )}
      </div>
    </Modal>
  )
}
