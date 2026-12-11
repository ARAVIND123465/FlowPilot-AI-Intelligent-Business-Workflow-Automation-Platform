import { useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Download,
  FileSpreadsheet,
  Search,
  Filter,
  RotateCw,
  Eye,
  Trash2,
  CheckCircle2,
  HardDrive,
  FileCode2,
  Sparkles,
  ArrowUpRight,
} from 'lucide-react'
import { PageHeader } from '../../components/layout/PageHeader'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '../../components/ui/Card'
import { Button } from '../../components/ui/Button'
import { Badge, type BadgeVariant } from '../../components/ui/Badge'
import { Alert } from '../../components/ui/Alert'
import { Modal } from '../../components/ui/Modal'
import { EmptyState } from '../../components/ui/EmptyState'
import { Skeleton } from '../../components/ui/Skeleton'
import { FileDropzone } from '../../components/upload/FileDropzone'
import {
  detectFileExtension,
  formatFileSize,
  validateUploadFile,
} from '../../utils/fileValidation'
import {
  EXPECTED_BUSINESS_COLUMNS,
  MAX_UPLOAD_SIZE_LABEL,
  MOCK_UPLOAD_HISTORY,
  SUPPORTED_FILE_FORMATS,
} from '../../data/mockUploads'
import type { FileProcessingStatus, UploadedFileRecord } from '../../types'
import { cn } from '../../utils/cn'

const statusBadgeMap: Record<
  FileProcessingStatus,
  { label: string; variant: BadgeVariant }
> = {
  processed: { label: 'Processed', variant: 'success' },
  processing: { label: 'Processing', variant: 'brand' },
  failed: { label: 'Failed', variant: 'error' },
  queued: { label: 'Queued', variant: 'neutral' },
}

export function FileUploadPage() {
  const navigate = useNavigate()
  const progressTimerRef = useRef<number | null>(null)

  // Dropzone & upload simulation state
  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [validationError, setValidationError] = useState<string | null>(null)
  const [isUploading, setIsUploading] = useState(false)
  const [uploadProgress, setUploadProgress] = useState(0)
  const [notification, setNotification] = useState<{
    variant: 'success' | 'error'
    title: string
    message: string
  } | null>(null)

  // Upload History state
  const [history, setHistory] = useState<UploadedFileRecord[]>(MOCK_UPLOAD_HISTORY)
  const [searchQuery, setSearchQuery] = useState('')
  const [statusFilter, setStatusFilter] = useState<'all' | FileProcessingStatus>('all')
  const [isRefreshing, setIsRefreshing] = useState(false)
  const [inspectedFile, setInspectedFile] = useState<UploadedFileRecord | null>(null)

  useEffect(() => {
    return () => {
      if (progressTimerRef.current !== null) {
        window.clearInterval(progressTimerRef.current)
      }
    }
  }, [])

  const filteredHistory = useMemo(() => {
    const q = searchQuery.trim().toLowerCase()
    return history.filter((item) => {
      const matchesStatus = statusFilter === 'all' || item.status === statusFilter
      const matchesSearch =
        !q ||
        item.name.toLowerCase().includes(q) ||
        item.uploadedBy.toLowerCase().includes(q)
      return matchesStatus && matchesSearch
    })
  }, [history, searchQuery, statusFilter])

  const handleFileSelect = (file: File) => {
    setNotification(null)
    setUploadProgress(0)

    const result = validateUploadFile(file)
    if (!result.valid) {
      setSelectedFile(null)
      setValidationError(result.error ?? 'Invalid file selected.')
      return
    }

    setValidationError(null)
    setSelectedFile(file)
  }

  const handleFileRemove = () => {
    setSelectedFile(null)
    setValidationError(null)
    setUploadProgress(0)
  }

  const handleUpload = () => {
    if (!selectedFile || isUploading) return

    setNotification(null)
    setIsUploading(true)
    setUploadProgress(15)

    const fileToUpload = selectedFile
    const willSimulateFail =
      fileToUpload.name.toLowerCase().includes('fail') ||
      fileToUpload.name.toLowerCase().includes('error')

    progressTimerRef.current = window.setInterval(() => {
      setUploadProgress((prev) => {
        const next = prev + 25
        if (next >= 100) {
          if (progressTimerRef.current !== null) {
            window.clearInterval(progressTimerRef.current)
            progressTimerRef.current = null
          }

          window.setTimeout(() => {
            setIsUploading(false)
            setUploadProgress(0)
            setSelectedFile(null)

            const ext = detectFileExtension(fileToUpload.name)
            const newRecord: UploadedFileRecord = {
              id: `upl-${Math.floor(1050 + Math.random() * 900)}`,
              name: fileToUpload.name,
              size: formatFileSize(fileToUpload.size),
              type: ext === 'CSV' ? 'CSV' : 'Excel',
              uploadedAt: 'Just now',
              uploadedBy: 'Alex Morgan',
              rows: willSimulateFail ? 0 : 1240,
              status: willSimulateFail ? 'failed' : 'processed',
            }

            setHistory((prevHistory) => [newRecord, ...prevHistory])

            if (willSimulateFail) {
              setNotification({
                variant: 'error',
                title: 'Schema validation failed',
                message: `"${fileToUpload.name}" could not be processed. Verify that all 7 expected columns are present and retry.`,
              })
            } else {
              setNotification({
                variant: 'success',
                title: 'File uploaded and validated',
                message: `"${fileToUpload.name}" (${newRecord.size}) has been queued with ${newRecord.rows.toLocaleString()} simulated records.`,
              })
            }
          }, 250)

          return 100
        }
        return next
      })
    }, 240)
  }

  const handleLoadSampleFile = () => {
    const csvSample = [
      EXPECTED_BUSINESS_COLUMNS.join(','),
      'ORD-9021,Northstar Logistics,ops@northstar.com,Enterprise Workflow License,12,249.00,2026-12-09',
      'ORD-9022,Acme Retail Group,finance@acmeretail.com,Automation Seat Pack,25,189.00,2026-12-09',
    ].join('\n')
    const sampleFile = new File([csvSample], 'q4_orders_sample.csv', {
      type: 'text/csv',
    })
    handleFileSelect(sampleFile)
  }

  const handleDownloadTemplate = () => {
    const csvContent = `${EXPECTED_BUSINESS_COLUMNS.join(',')}\nORD-1001,Jane Doe,jane@company.com,Pro Automation Plan,4,199.00,2026-12-09\n`
    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.setAttribute('download', 'flowpilot_business_data_template.csv')
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    URL.revokeObjectURL(url)
  }

  const handleRefreshHistory = () => {
    setIsRefreshing(true)
    window.setTimeout(() => {
      setIsRefreshing(false)
    }, 450)
  }

  const handleRetryFile = (recordId: string) => {
    setHistory((prev) =>
      prev.map((item) =>
        item.id === recordId
          ? { ...item, status: 'processed', rows: 1840, uploadedAt: 'Reprocessed just now' }
          : item,
      ),
    )
    setNotification({
      variant: 'success',
      title: 'File reprocessed',
      message: 'The selected file passed validation on retry.',
    })
  }

  const handleDeleteHistoryItem = (recordId: string) => {
    setHistory((prev) => prev.filter((item) => item.id !== recordId))
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Upload Business Data"
        description="Upload your business files to validate and process your records."
        actions={
          <>
            <Button
              variant="outline"
              size="sm"
              onClick={handleDownloadTemplate}
              leftIcon={<Download className="h-3.5 w-3.5" />}
            >
              Download Template
            </Button>
            <Button
              variant="primary"
              size="sm"
              onClick={() => navigate('/executions')}
              rightIcon={<ArrowUpRight className="h-3.5 w-3.5" />}
            >
              Execution History
            </Button>
          </>
        }
      />

      {notification && (
        <Alert
          variant={notification.variant}
          title={notification.title}
          onDismiss={() => setNotification(null)}
        >
          {notification.message}
        </Alert>
      )}

      {/* Top Section: Dropzone (8 cols) + File Requirements Info (4 cols) */}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
        <div className="xl:col-span-8">
          <Card className="rounded-2xl border-slate-200/90 shadow-2xs">
            <CardHeader className="flex-row items-center justify-between gap-3">
              <div>
                <CardTitle>Upload Data File</CardTitle>
                <CardDescription>
                  Select or drop a structured CSV or Excel workbook to stage records.
                </CardDescription>
              </div>
              <button
                type="button"
                onClick={handleLoadSampleFile}
                disabled={isUploading}
                className="inline-flex items-center gap-1.5 rounded-lg border border-brand-200 bg-brand-50/70 px-2.5 py-1.5 text-xs font-semibold text-brand-700 hover:bg-brand-100/80 transition-colors disabled:opacity-50 cursor-pointer shrink-0"
              >
                <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                Load sample CSV
              </button>
            </CardHeader>

            <CardContent>
              <FileDropzone
                selectedFile={selectedFile}
                isUploading={isUploading}
                uploadProgress={uploadProgress}
                validationError={validationError}
                onFileSelect={handleFileSelect}
                onFileRemove={handleFileRemove}
                onUpload={handleUpload}
              />
            </CardContent>
          </Card>
        </div>

        {/* File Information & Schema Specification */}
        <aside className="xl:col-span-4">
          <Card className="h-full rounded-2xl border-slate-200/90 shadow-2xs">
            <CardHeader>
              <CardTitle>File Specifications</CardTitle>
              <CardDescription>
                Requirements checked before workflow ingestion.
              </CardDescription>
            </CardHeader>

            <CardContent className="space-y-5">
              <div className="grid grid-cols-2 gap-3">
                <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-3">
                  <div className="flex items-center gap-1.5 text-xs font-medium text-slate-500">
                    <HardDrive className="h-3.5 w-3.5 text-brand-600" />
                    Max File Size
                  </div>
                  <p className="mt-1 text-base font-semibold text-navy-900">
                    {MAX_UPLOAD_SIZE_LABEL}
                  </p>
                </div>

                <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-3">
                  <div className="flex items-center gap-1.5 text-xs font-medium text-slate-500">
                    <FileCode2 className="h-3.5 w-3.5 text-brand-600" />
                    Formats
                  </div>
                  <p className="mt-1 text-sm font-semibold text-navy-900">
                    {SUPPORTED_FILE_FORMATS.map((f) => f.label).join(', ')}
                  </p>
                </div>
              </div>

              <div>
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Expected Columns
                </p>
                <p className="mt-1 text-xs text-slate-500">
                  Include these column headers in row 1 for schema validation:
                </p>

                <ul className="mt-3 grid grid-cols-1 gap-1.5 sm:grid-cols-2 xl:grid-cols-1">
                  {EXPECTED_BUSINESS_COLUMNS.map((col) => (
                    <li
                      key={col}
                      className="flex items-center justify-between rounded-lg border border-slate-200/80 bg-white px-3 py-1.5"
                    >
                      <code className="font-mono text-xs font-medium text-navy-900">
                        {col}
                      </code>
                      <CheckCircle2
                        className="h-3.5 w-3.5 text-emerald-500 shrink-0"
                        aria-hidden="true"
                      />
                    </li>
                  ))}
                </ul>
              </div>
            </CardContent>
          </Card>
        </aside>
      </div>

      {/* Upload History Table */}
      <Card className="rounded-2xl border-slate-200/90 shadow-2xs overflow-hidden">
        <div className="flex flex-col gap-3 border-b border-slate-100 px-6 py-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="text-base font-semibold text-navy-900">
              Upload History
            </h2>
            <p className="text-xs text-slate-500">
              Recent business spreadsheets staged and validated in this workspace.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {/* Search input */}
            <div className="relative">
              <Search
                className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-slate-400"
                aria-hidden="true"
              />
              <input
                type="search"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search file name..."
                aria-label="Search upload history"
                className="h-8 w-44 sm:w-52 rounded-lg border border-slate-200 bg-slate-50/70 pl-8 pr-3 text-xs text-slate-900 placeholder:text-slate-400 focus:border-brand-500 focus:bg-white focus:outline-none"
              />
            </div>

            {/* Status filter */}
            <div className="relative inline-flex items-center">
              <Filter
                className="pointer-events-none absolute left-2.5 h-3.5 w-3.5 text-slate-400"
                aria-hidden="true"
              />
              <select
                aria-label="Filter uploads by status"
                value={statusFilter}
                onChange={(e) =>
                  setStatusFilter(e.target.value as 'all' | FileProcessingStatus)
                }
                className="h-8 rounded-lg border border-slate-200 bg-white pl-8 pr-2.5 text-xs font-medium text-slate-700 focus:border-brand-500 focus:outline-none cursor-pointer"
              >
                <option value="all">All statuses</option>
                <option value="processed">Processed</option>
                <option value="processing">Processing</option>
                <option value="failed">Failed</option>
                <option value="queued">Queued</option>
              </select>
            </div>

            <Button
              variant="outline"
              size="sm"
              onClick={handleRefreshHistory}
              isLoading={isRefreshing}
              leftIcon={<RotateCw className="h-3.5 w-3.5" />}
            >
              Refresh
            </Button>
          </div>
        </div>

        {isRefreshing ? (
          <div className="p-6 space-y-3">
            {[1, 2, 3, 4].map((row) => (
              <div key={row} className="flex items-center justify-between gap-4">
                <Skeleton className="h-5 w-52" />
                <Skeleton className="h-5 w-28" />
                <Skeleton className="h-5 w-16" />
                <Skeleton className="h-5 w-20" />
              </div>
            ))}
          </div>
        ) : filteredHistory.length === 0 ? (
          <div className="p-6">
            <EmptyState
              title="No matching uploads found"
              description="Adjust your search term or status filter, or upload a new CSV or Excel file above."
              action={
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => {
                    setSearchQuery('')
                    setStatusFilter('all')
                  }}
                >
                  Clear filters
                </Button>
              }
            />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-100 bg-slate-50/70 text-[11px] font-medium uppercase tracking-wider text-slate-400">
                  <th className="py-3 pl-6 pr-3">File Name</th>
                  <th className="py-3 px-3">Upload Date</th>
                  <th className="py-3 px-3">File Size</th>
                  <th className="py-3 px-3">Total Records</th>
                  <th className="py-3 px-3">Status</th>
                  <th className="py-3 pl-3 pr-6 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-xs">
                {filteredHistory.map((item) => {
                  const badge = statusBadgeMap[item.status]
                  return (
                    <tr
                      key={item.id}
                      className="transition-colors hover:bg-slate-50/80"
                    >
                      <td className="py-3.5 pl-6 pr-3">
                        <div className="flex items-center gap-3">
                          <div
                            className={cn(
                              'flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border',
                              item.type === 'CSV'
                                ? 'border-emerald-200/80 bg-emerald-50 text-emerald-600'
                                : 'border-brand-200/80 bg-brand-50 text-brand-600',
                            )}
                          >
                            <FileSpreadsheet className="h-4 w-4" aria-hidden="true" />
                          </div>
                          <div className="min-w-0">
                            <p className="truncate font-semibold text-navy-900 max-w-[240px]">
                              {item.name}
                            </p>
                            <p className="text-[11px] text-slate-400">
                              {item.type} · Uploaded by {item.uploadedBy}
                            </p>
                          </div>
                        </div>
                      </td>
                      <td className="py-3.5 px-3 text-slate-600 whitespace-nowrap">
                        {item.uploadedAt}
                      </td>
                      <td className="py-3.5 px-3 font-mono text-slate-700 tabular-nums whitespace-nowrap">
                        {item.size}
                      </td>
                      <td className="py-3.5 px-3 font-mono text-slate-700 tabular-nums">
                        {item.rows > 0 ? item.rows.toLocaleString() : '—'}
                      </td>
                      <td className="py-3.5 px-3">
                        <Badge variant={badge.variant} dot>
                          {badge.label}
                        </Badge>
                      </td>
                      <td className="py-3.5 pl-3 pr-6 text-right">
                        <div className="inline-flex items-center justify-end gap-1">
                          {item.status === 'failed' && (
                            <button
                              type="button"
                              onClick={() => handleRetryFile(item.id)}
                              title="Retry validation"
                              aria-label={`Retry ${item.name}`}
                              className="rounded-md p-1.5 text-amber-600 hover:bg-amber-50 transition-colors cursor-pointer"
                            >
                              <RotateCw className="h-3.5 w-3.5" />
                            </button>
                          )}
                          <button
                            type="button"
                            onClick={() => setInspectedFile(item)}
                            title="View file details"
                            aria-label={`Inspect ${item.name}`}
                            className="rounded-md p-1.5 text-slate-400 hover:bg-slate-100 hover:text-brand-600 transition-colors cursor-pointer"
                          >
                            <Eye className="h-3.5 w-3.5" />
                          </button>
                          <button
                            type="button"
                            onClick={() => handleDeleteHistoryItem(item.id)}
                            title="Remove from history"
                            aria-label={`Remove ${item.name}`}
                            className="rounded-md p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600 transition-colors cursor-pointer"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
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
      </Card>

      {/* File Details Modal */}
      <Modal
        isOpen={Boolean(inspectedFile)}
        onClose={() => setInspectedFile(null)}
        title={inspectedFile?.name ?? 'File Details'}
        description="Uploaded dataset summary and schema verification status."
        size="md"
        footer={
          <Button onClick={() => setInspectedFile(null)}>Close</Button>
        }
      >
        {inspectedFile && (
          <div className="space-y-4 text-xs">
            <div className="grid grid-cols-2 gap-3">
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                <p className="text-slate-500">Format &amp; Size</p>
                <p className="mt-1 font-semibold text-navy-900">
                  {inspectedFile.type} · {inspectedFile.size}
                </p>
              </div>
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                <p className="text-slate-500">Total Records</p>
                <p className="mt-1 font-semibold text-navy-900 tabular-nums">
                  {inspectedFile.rows > 0
                    ? inspectedFile.rows.toLocaleString()
                    : '0 (Failed)'}
                </p>
              </div>
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                <p className="text-slate-500">Uploaded By</p>
                <p className="mt-1 font-semibold text-navy-900">
                  {inspectedFile.uploadedBy}
                </p>
              </div>
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                <p className="text-slate-500">Status</p>
                <div className="mt-1">
                  <Badge variant={statusBadgeMap[inspectedFile.status].variant} dot>
                    {statusBadgeMap[inspectedFile.status].label}
                  </Badge>
                </div>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 p-3.5">
              <p className="font-semibold text-navy-900 mb-2">
                Expected Business Schema
              </p>
              <div className="flex flex-wrap gap-1.5">
                {EXPECTED_BUSINESS_COLUMNS.map((col) => (
                  <code
                    key={col}
                    className="rounded bg-slate-100 px-2 py-1 font-mono text-[11px] text-slate-700"
                  >
                    {col}
                  </code>
                ))}
              </div>
            </div>
          </div>
        )}
      </Modal>
    </div>
  )
}
