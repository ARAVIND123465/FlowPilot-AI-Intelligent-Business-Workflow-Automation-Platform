import { useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  UploadCloud,
  RotateCw,
  Search,
  Filter,
  Calendar,
  ArrowUpDown,
  FileSpreadsheet,
  CheckCircle2,
  Loader2,
  XCircle,
  MoreHorizontal,
  Eye,
  Download,
  Trash2,
  AlertTriangle,
  Files as FilesIcon,
} from 'lucide-react'
import { PageHeader } from '../../components/layout/PageHeader'
import { Card } from '../../components/ui/Card'
import { Button } from '../../components/ui/Button'
import { Badge, type BadgeVariant } from '../../components/ui/Badge'
import { Alert } from '../../components/ui/Alert'
import { Modal } from '../../components/ui/Modal'
import { EmptyState } from '../../components/ui/EmptyState'
import { Skeleton } from '../../components/ui/Skeleton'
import { FileDetailModal } from '../../components/files/FileDetailModal'
import {
  MOCK_WORKSPACE_FILES,
  type WorkspaceFileRecord,
  type WorkspaceFileStatus,
  type WorkspaceFileType,
} from '../../data/mockFiles'
import {
  filterAndSortFiles,
  type FileDateRange,
  type FileSortOrder,
} from '../../utils/fileFilters'
import { cn } from '../../utils/cn'

const statusBadgeMap: Record<
  WorkspaceFileStatus,
  { label: string; variant: BadgeVariant }
> = {
  Processed: { label: 'Processed', variant: 'success' },
  Processing: { label: 'Processing', variant: 'brand' },
  Failed: { label: 'Failed', variant: 'error' },
}

export function FilesPage() {
  const navigate = useNavigate()

  const [files, setFiles] = useState<WorkspaceFileRecord[]>(MOCK_WORKSPACE_FILES)
  const [referenceNow, setReferenceNow] = useState(() => Date.now())

  // Search, Filters & Sort
  const [search, setSearch] = useState('')
  const [fileTypeFilter, setFileTypeFilter] = useState<'All' | WorkspaceFileType>(
    'All',
  )
  const [statusFilter, setStatusFilter] = useState<'All' | WorkspaceFileStatus>(
    'All',
  )
  const [dateRange, setDateRange] = useState<FileDateRange>('all')
  const [sortOrder, setSortOrder] = useState<FileSortOrder>('newest')

  // Interactive UI states
  const [isRefreshing, setIsRefreshing] = useState(false)
  const [openMenuId, setOpenMenuId] = useState<string | null>(null)
  const [detailFile, setDetailFile] = useState<WorkspaceFileRecord | null>(null)
  const [reprocessTarget, setReprocessTarget] =
    useState<WorkspaceFileRecord | null>(null)
  const [deleteTarget, setDeleteTarget] = useState<WorkspaceFileRecord | null>(
    null,
  )
  const [banner, setBanner] = useState<{
    variant: 'success' | 'info'
    title: string
    message: string
  } | null>(null)

  const tableContainerRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const handleOutside = (event: MouseEvent) => {
      if (
        tableContainerRef.current &&
        !tableContainerRef.current.contains(event.target as Node)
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
      total: files.length,
      processed: files.filter((f) => f.status === 'Processed').length,
      processing: files.filter((f) => f.status === 'Processing').length,
      failed: files.filter((f) => f.status === 'Failed').length,
    }
  }, [files])

  const visibleFiles = useMemo(
    () =>
      filterAndSortFiles(
        files,
        {
          search,
          fileType: fileTypeFilter,
          status: statusFilter,
          dateRange,
          sortOrder,
        },
        referenceNow,
      ),
    [files, search, fileTypeFilter, statusFilter, dateRange, sortOrder, referenceNow],
  )

  const hasActiveFilters =
    search.trim() !== '' ||
    fileTypeFilter !== 'All' ||
    statusFilter !== 'All' ||
    dateRange !== 'all'

  const resetFilters = () => {
    setSearch('')
    setFileTypeFilter('All')
    setStatusFilter('All')
    setDateRange('all')
    setSortOrder('newest')
  }

  const handleRefresh = () => {
    setIsRefreshing(true)
    window.setTimeout(() => {
      setReferenceNow(Date.now())
      setIsRefreshing(false)
    }, 450)
  }

  const handleDemoDownload = (file: WorkspaceFileRecord) => {
    setOpenMenuId(null)
    setBanner({
      variant: 'info',
      title: 'Demo download preview',
      message: `Prepared "${file.name}" (${file.fileSize}) in demo mode. No actual file download or backend request was executed.`,
    })
  }

  const handleConfirmReprocess = () => {
    if (!reprocessTarget) return
    const target = reprocessTarget
    const nowMs = Date.now()
    setReferenceNow(nowMs)

    setFiles((prev) =>
      prev.map((item) =>
        item.id === target.id
          ? {
              ...item,
              status: 'Processed',
              uploadDate: 'Reprocessed just now',
              uploadTimestamp: nowMs,
              validationErrors: [],
              processingSummary: `Reprocessed ${item.recordCount.toLocaleString()} records cleanly in frontend demo mode.`,
            }
          : item,
      ),
    )
    setReprocessTarget(null)
    setBanner({
      variant: 'success',
      title: 'File reprocessed (Demo)',
      message: `"${target.name}" status updated to Processed locally.`,
    })
  }

  const handleConfirmDelete = () => {
    if (!deleteTarget) return
    const target = deleteTarget
    setFiles((prev) => prev.filter((item) => item.id !== target.id))
    setDeleteTarget(null)
    setBanner({
      variant: 'info',
      title: 'File removed',
      message: `"${target.name}" was deleted from the workspace files list.`,
    })
  }

  const summaryCards = [
    {
      label: 'Total Files',
      value: summary.total,
      caption: 'Uploaded workspace datasets',
      icon: FilesIcon,
      tone: 'bg-slate-100 text-navy-900 border-slate-200',
      filterStatus: 'All' as const,
    },
    {
      label: 'Successfully Processed',
      value: summary.processed,
      caption: 'Validated & ready',
      icon: CheckCircle2,
      tone: 'bg-emerald-50 text-emerald-600 border-emerald-200/80',
      filterStatus: 'Processed' as const,
    },
    {
      label: 'Processing',
      value: summary.processing,
      caption: 'Active ingestion queue',
      icon: Loader2,
      tone: 'bg-brand-50 text-brand-600 border-brand-200/80',
      filterStatus: 'Processing' as const,
    },
    {
      label: 'Failed',
      value: summary.failed,
      caption: 'Validation issues detected',
      icon: XCircle,
      tone: 'bg-rose-50 text-rose-600 border-rose-200/80',
      filterStatus: 'Failed' as const,
    },
  ]

  return (
    <div className="space-y-6">
      <PageHeader
        title="Files"
        description="View and manage files uploaded to your workspace."
        actions={
          <>
            <Button
              type="button"
              variant="outline"
              size="md"
              onClick={handleRefresh}
              isLoading={isRefreshing}
              leftIcon={<RotateCw className="h-4 w-4" />}
            >
              Refresh
            </Button>
            <Button
              type="button"
              size="md"
              onClick={() => navigate('/upload')}
              leftIcon={<UploadCloud className="h-4 w-4" />}
            >
              Upload File
            </Button>
          </>
        }
      />

      {banner && (
        <Alert
          variant={banner.variant}
          title={banner.title}
          onDismiss={() => setBanner(null)}
        >
          {banner.message}
        </Alert>
      )}

      {/* Four Summary Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {summaryCards.map((card) => {
          const Icon = card.icon
          const active =
            card.filterStatus !== 'All' && statusFilter === card.filterStatus
          return (
            <button
              key={card.label}
              type="button"
              onClick={() =>
                setStatusFilter((prev) =>
                  prev === card.filterStatus ? 'All' : card.filterStatus,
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
                <Icon
                  className={cn(
                    'h-5 w-5',
                    card.label === 'Processing' && 'animate-spin',
                  )}
                  aria-hidden="true"
                />
              </div>
            </button>
          )
        })}
      </div>

      {/* Search, Filters & Files Table */}
      <div ref={tableContainerRef}>
        <Card className="rounded-2xl border-slate-200/90 shadow-2xs overflow-visible">
          <div className="border-b border-slate-100 px-5 py-4 space-y-3">
            <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
              {/* Search by file name */}
              <div className="relative flex-1 max-w-md">
                <Search
                  className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400"
                  aria-hidden="true"
                />
                <input
                  type="search"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search by file name..."
                  aria-label="Search files by name"
                  className="h-9 w-full rounded-lg border border-slate-200 bg-slate-50/70 pl-9 pr-3 text-xs sm:text-sm text-slate-900 placeholder:text-slate-400 focus:border-brand-500 focus:bg-white focus:outline-none focus:ring-4 focus:ring-brand-500/15"
                />
              </div>

              {/* Filter Selects & Sort */}
              <div className="flex flex-wrap items-center gap-2">
                <select
                  aria-label="Filter by file type"
                  value={fileTypeFilter}
                  onChange={(e) =>
                    setFileTypeFilter(e.target.value as 'All' | WorkspaceFileType)
                  }
                  className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-xs font-medium text-slate-700 focus:border-brand-500 focus:outline-none cursor-pointer"
                >
                  <option value="All">Type: All</option>
                  <option value="CSV">CSV</option>
                  <option value="XLS">XLS</option>
                  <option value="XLSX">XLSX</option>
                </select>

                <div className="relative inline-flex items-center">
                  <Filter
                    className="pointer-events-none absolute left-2.5 h-3.5 w-3.5 text-slate-400"
                    aria-hidden="true"
                  />
                  <select
                    aria-label="Filter by processing status"
                    value={statusFilter}
                    onChange={(e) =>
                      setStatusFilter(e.target.value as 'All' | WorkspaceFileStatus)
                    }
                    className="h-9 rounded-lg border border-slate-200 bg-white pl-8 pr-3 text-xs font-medium text-slate-700 focus:border-brand-500 focus:outline-none cursor-pointer"
                  >
                    <option value="All">Status: All</option>
                    <option value="Processed">Processed</option>
                    <option value="Processing">Processing</option>
                    <option value="Failed">Failed</option>
                  </select>
                </div>

                <div className="relative inline-flex items-center">
                  <Calendar
                    className="pointer-events-none absolute left-2.5 h-3.5 w-3.5 text-slate-400"
                    aria-hidden="true"
                  />
                  <select
                    aria-label="Filter by upload date"
                    value={dateRange}
                    onChange={(e) => setDateRange(e.target.value as FileDateRange)}
                    className="h-9 rounded-lg border border-slate-200 bg-white pl-8 pr-3 text-xs font-medium text-slate-700 focus:border-brand-500 focus:outline-none cursor-pointer"
                  >
                    <option value="all">Date: All</option>
                    <option value="24h">Last 24 hours</option>
                    <option value="7d">Last 7 days</option>
                    <option value="30d">Last 30 days</option>
                  </select>
                </div>

                <button
                  type="button"
                  onClick={() =>
                    setSortOrder((prev) =>
                      prev === 'newest' ? 'oldest' : 'newest',
                    )
                  }
                  className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 text-xs font-medium text-slate-700 hover:bg-slate-50 transition-colors cursor-pointer"
                >
                  <ArrowUpDown className="h-3.5 w-3.5 text-slate-400" />
                  <span>
                    Upload date: {sortOrder === 'newest' ? 'Newest' : 'Oldest'}
                  </span>
                </button>

                {hasActiveFilters && (
                  <Button variant="ghost" size="sm" onClick={resetFilters}>
                    Reset
                  </Button>
                )}
              </div>
            </div>

            <p className="text-xs text-slate-500">
              Showing <strong className="text-navy-900">{visibleFiles.length}</strong>{' '}
              of {files.length} files
            </p>
          </div>

          {isRefreshing ? (
            <div className="p-6 space-y-3">
              {[1, 2, 3, 4].map((row) => (
                <div key={row} className="flex items-center justify-between gap-4">
                  <Skeleton className="h-5 w-44" />
                  <Skeleton className="h-5 w-14" />
                  <Skeleton className="h-5 w-16" />
                  <Skeleton className="h-5 w-28" />
                  <Skeleton className="h-5 w-24" />
                  <Skeleton className="h-5 w-36" />
                </div>
              ))}
            </div>
          ) : files.length === 0 ? (
            <div className="p-8">
              <EmptyState
                title="No files uploaded yet"
                description="Upload a CSV, XLS, or XLSX spreadsheet to stage and validate records in your workspace."
                action={
                  <Button
                    size="sm"
                    onClick={() => navigate('/upload')}
                    leftIcon={<UploadCloud className="h-3.5 w-3.5" />}
                  >
                    Upload File
                  </Button>
                }
              />
            </div>
          ) : visibleFiles.length === 0 ? (
            <div className="p-8">
              <EmptyState
                title="No files match your filters"
                description="Adjust your search query, file type, status, or date range to view uploaded files."
                action={
                  <Button variant="outline" size="sm" onClick={resetFilters}>
                    Reset filters
                  </Button>
                }
              />
            </div>
          ) : (
            <div className="overflow-x-auto min-h-[230px]">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-slate-100 bg-slate-50/70 text-[11px] font-medium uppercase tracking-wider text-slate-400">
                    <th className="py-3 pl-6 pr-3">File Name</th>
                    <th className="py-3 px-3">File Type</th>
                    <th className="py-3 px-3">File Size</th>
                    <th className="py-3 px-3">Uploaded By</th>
                    <th className="py-3 px-3">Upload Date</th>
                    <th className="py-3 px-3">Processing Status</th>
                    <th className="py-3 px-3">Related Workflow</th>
                    <th className="py-3 pl-3 pr-6 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-xs">
                  {visibleFiles.map((file, index) => {
                    const badge = statusBadgeMap[file.status]
                    const isMenuOpen = openMenuId === file.id
                    const openUpward =
                      visibleFiles.length > 2 &&
                      index >= visibleFiles.length - 2

                    return (
                      <tr
                        key={file.id}
                        className="transition-colors hover:bg-slate-50/80"
                      >
                        <td className="py-3.5 pl-6 pr-3 whitespace-nowrap">
                          <button
                            type="button"
                            onClick={() => setDetailFile(file)}
                            className="flex items-center gap-2.5 text-left group cursor-pointer"
                          >
                            <div
                              className={cn(
                                'flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border',
                                file.fileType === 'CSV'
                                  ? 'border-emerald-200/80 bg-emerald-50 text-emerald-600'
                                  : 'border-brand-200/80 bg-brand-50 text-brand-600',
                              )}
                            >
                              <FileSpreadsheet className="h-4 w-4" aria-hidden="true" />
                            </div>
                            <span className="font-semibold text-navy-900 group-hover:text-brand-600 transition-colors">
                              {file.name}
                            </span>
                          </button>
                        </td>
                        <td className="py-3.5 px-3 whitespace-nowrap">
                          <span className="rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 font-mono text-[11px] font-medium text-slate-700">
                            {file.fileType}
                          </span>
                        </td>
                        <td className="py-3.5 px-3 font-mono text-slate-700 tabular-nums whitespace-nowrap">
                          {file.fileSize}
                        </td>
                        <td className="py-3.5 px-3 text-slate-600 whitespace-nowrap">
                          {file.uploadedBy}
                        </td>
                        <td className="py-3.5 px-3 text-slate-600 whitespace-nowrap tabular-nums">
                          {file.uploadDate}
                        </td>
                        <td className="py-3.5 px-3 whitespace-nowrap">
                          <Badge variant={badge.variant} dot>
                            {badge.label}
                          </Badge>
                        </td>
                        <td className="py-3.5 px-3 text-slate-700 whitespace-nowrap">
                          {file.relatedWorkflow}
                        </td>
                        <td className="py-3.5 pl-3 pr-6 text-right whitespace-nowrap relative">
                          <button
                            type="button"
                            onClick={() =>
                              setOpenMenuId((prev) =>
                                prev === file.id ? null : file.id,
                              )
                            }
                            aria-label={`Actions for ${file.name}`}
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
                                  setDetailFile(file)
                                }}
                                className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 hover:text-navy-900 cursor-pointer"
                              >
                                <Eye className="h-3.5 w-3.5 text-slate-400" />
                                View Details
                              </button>

                              <button
                                type="button"
                                role="menuitem"
                                onClick={() => handleDemoDownload(file)}
                                className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 hover:text-navy-900 cursor-pointer"
                              >
                                <Download className="h-3.5 w-3.5 text-slate-400" />
                                Download
                              </button>

                              <button
                                type="button"
                                role="menuitem"
                                onClick={() => {
                                  setOpenMenuId(null)
                                  setReprocessTarget(file)
                                }}
                                className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 hover:text-navy-900 cursor-pointer"
                              >
                                <RotateCw className="h-3.5 w-3.5 text-brand-600" />
                                Reprocess
                              </button>

                              <div className="my-1 border-t border-slate-100" />

                              <button
                                type="button"
                                role="menuitem"
                                onClick={() => {
                                  setOpenMenuId(null)
                                  setDeleteTarget(file)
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

      {/* File Details Modal */}
      <FileDetailModal
        file={detailFile}
        onClose={() => setDetailFile(null)}
        onReprocess={setReprocessTarget}
      />

      {/* Reprocess Confirmation Modal */}
      <Modal
        isOpen={Boolean(reprocessTarget)}
        onClose={() => setReprocessTarget(null)}
        title="Reprocess File"
        description="Simulate re-running schema validation and workflow ingestion."
        size="sm"
        footer={
          <>
            <Button variant="outline" onClick={() => setReprocessTarget(null)}>
              Cancel
            </Button>
            <Button onClick={handleConfirmReprocess}>Confirm Reprocess</Button>
          </>
        }
      >
        {reprocessTarget && (
          <div className="rounded-xl border border-brand-200 bg-brand-50/50 p-4 text-xs text-slate-700 leading-relaxed">
            Reprocess <strong className="text-navy-900">{reprocessTarget.name}</strong>{' '}
            ({reprocessTarget.recordCount.toLocaleString()} records) through{' '}
            <strong className="text-navy-900">{reprocessTarget.relatedWorkflow}</strong>?
            This updates the file status locally in demo mode.
          </div>
        )}
      </Modal>

      {/* Delete Confirmation Modal */}
      <Modal
        isOpen={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        title="Delete File"
        description="Remove this uploaded file from your workspace directory."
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
                {deleteTarget.fileType} · {deleteTarget.fileSize} uploaded by{' '}
                {deleteTarget.uploadedBy}. This removes the entry from your demo
                file table.
              </p>
            </div>
          </div>
        )}
      </Modal>
    </div>
  )
}
