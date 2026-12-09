import { useRef, useState, type ChangeEvent, type DragEvent } from 'react'
import {
  UploadCloud,
  FileSpreadsheet,
  X,
  FolderOpen,
  CheckCircle2,
  AlertCircle,
} from 'lucide-react'
import { Button } from '../ui/Button'
import { Badge } from '../ui/Badge'
import {
  MAX_UPLOAD_SIZE_LABEL,
  SUPPORTED_FILE_FORMATS,
} from '../../data/mockUploads'
import {
  detectFileExtension,
  formatFileSize,
} from '../../utils/fileValidation'
import { cn } from '../../utils/cn'

interface FileDropzoneProps {
  selectedFile: File | null
  isUploading: boolean
  uploadProgress: number
  validationError: string | null
  onFileSelect: (file: File) => void
  onFileRemove: () => void
  onUpload: () => void
}

/**
 * Reusable drag-and-drop business file uploader supporting CSV, XLSX, and XLS
 * with client-side validation, selected file preview, and progress bar.
 */
export function FileDropzone({
  selectedFile,
  isUploading,
  uploadProgress,
  validationError,
  onFileSelect,
  onFileRemove,
  onUpload,
}: FileDropzoneProps) {
  const inputRef = useRef<HTMLInputElement>(null)
  const [isDragging, setIsDragging] = useState(false)

  const handleDragEnter = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault()
    event.stopPropagation()
    if (!isUploading) setIsDragging(true)
  }

  const handleDragOver = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault()
    event.stopPropagation()
    if (!isUploading && !isDragging) setIsDragging(true)
  }

  const handleDragLeave = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault()
    event.stopPropagation()
    if (event.currentTarget.contains(event.relatedTarget as Node)) return
    setIsDragging(false)
  }

  const handleDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault()
    event.stopPropagation()
    setIsDragging(false)
    if (isUploading) return

    const droppedFile = event.dataTransfer.files?.[0]
    if (droppedFile) {
      onFileSelect(droppedFile)
    }
  }

  const handleInputChange = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0]
    if (file) {
      onFileSelect(file)
    }
    // Allow re-selecting the same file after removal
    event.target.value = ''
  }

  const handleBrowseClick = () => {
    if (!isUploading) {
      inputRef.current?.click()
    }
  }

  return (
    <div className="space-y-4">
      <input
        ref={inputRef}
        type="file"
        accept=".csv,.xlsx,.xls"
        onChange={handleInputChange}
        className="hidden"
        aria-label="Choose business data file"
      />

      {/* Drag & Drop Target */}
      <div
        onDragEnter={handleDragEnter}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        className={cn(
          'relative flex flex-col items-center justify-center rounded-2xl border-2 border-dashed px-6 py-10 text-center transition-all duration-150',
          isDragging
            ? 'border-brand-500 bg-brand-50/70 ring-4 ring-brand-500/10'
            : validationError
              ? 'border-rose-300 bg-rose-50/30'
              : 'border-slate-300 bg-slate-50/60 hover:border-brand-300 hover:bg-slate-50',
          isUploading && 'pointer-events-none opacity-75',
        )}
      >
        <div
          className={cn(
            'flex h-12 w-12 items-center justify-center rounded-xl border shadow-2xs transition-colors',
            isDragging
              ? 'border-brand-300 bg-brand-600 text-white'
              : 'border-slate-200 bg-white text-brand-600',
          )}
        >
          <UploadCloud className="h-6 w-6" aria-hidden="true" />
        </div>

        <h3 className="mt-4 text-sm font-semibold text-navy-900">
          {isDragging
            ? 'Drop your file here to attach'
            : 'Drag and drop your business spreadsheet here'}
        </h3>
        <p className="mt-1 text-xs text-slate-500">
          Supports structured spreadsheets up to {MAX_UPLOAD_SIZE_LABEL} per file
        </p>

        {/* Supported format badges */}
        <div className="mt-4 flex flex-wrap items-center justify-center gap-2">
          {SUPPORTED_FILE_FORMATS.map((fmt) => (
            <span
              key={fmt.ext}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-medium text-slate-700 shadow-2xs"
            >
              <FileSpreadsheet
                className={cn(
                  'h-3.5 w-3.5',
                  fmt.label === 'CSV' ? 'text-emerald-600' : 'text-brand-600',
                )}
                aria-hidden="true"
              />
              {fmt.label} ({fmt.ext})
            </span>
          ))}
        </div>

        <div className="mt-5">
          <Button
            type="button"
            variant="outline"
            size="md"
            onClick={handleBrowseClick}
            disabled={isUploading}
            leftIcon={<FolderOpen className="h-4 w-4 text-brand-600" />}
          >
            Browse Files
          </Button>
        </div>
      </div>

      {/* Inline Validation Error */}
      {validationError && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50/80 px-4 py-3 text-xs text-rose-800"
        >
          <AlertCircle className="h-4 w-4 text-rose-600 shrink-0 mt-0.5" />
          <span>{validationError}</span>
        </div>
      )}

      {/* Selected File Card + Upload Progress */}
      {selectedFile && (
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-2xs space-y-3.5">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-center gap-3 min-w-0">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-brand-200 bg-brand-50 text-brand-600">
                <FileSpreadsheet className="h-5 w-5" aria-hidden="true" />
              </div>
              <div className="min-w-0">
                <div className="flex items-center gap-2 flex-wrap">
                  <p className="truncate text-sm font-semibold text-navy-900">
                    {selectedFile.name}
                  </p>
                  <Badge variant="brand">
                    {detectFileExtension(selectedFile.name)}
                  </Badge>
                </div>
                <p className="mt-0.5 text-xs text-slate-500 tabular-nums">
                  {formatFileSize(selectedFile.size)} · Ready for validation
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2 shrink-0">
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={onFileRemove}
                disabled={isUploading}
                aria-label="Remove selected file"
                leftIcon={<X className="h-3.5 w-3.5" />}
              >
                Remove
              </Button>
              <Button
                type="button"
                variant="primary"
                size="sm"
                onClick={onUpload}
                isLoading={isUploading}
                loadingText="Uploading..."
                leftIcon={<CheckCircle2 className="h-3.5 w-3.5" />}
              >
                Upload File
              </Button>
            </div>
          </div>

          {(isUploading || uploadProgress > 0) && (
            <div className="space-y-1.5 pt-1">
              <div className="flex items-center justify-between text-xs">
                <span className="font-medium text-slate-600">
                  {uploadProgress < 75
                    ? 'Uploading file to workspace...'
                    : uploadProgress < 100
                      ? 'Validating expected columns...'
                      : 'Upload complete'}
                </span>
                <span className="font-mono font-semibold text-brand-700 tabular-nums">
                  {uploadProgress}%
                </span>
              </div>
              <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
                <div
                  className="h-full rounded-full bg-brand-600 transition-all duration-150"
                  style={{ width: `${uploadProgress}%` }}
                />
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
