import {
  MAX_UPLOAD_SIZE_BYTES,
  MAX_UPLOAD_SIZE_LABEL,
  SUPPORTED_FILE_FORMATS,
} from '../data/mockUploads'

export interface FileValidationResult {
  valid: boolean
  error?: string
}

export function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

export function detectFileExtension(fileName: string): 'CSV' | 'XLSX' | 'XLS' {
  const lower = fileName.toLowerCase()
  if (lower.endsWith('.xlsx')) return 'XLSX'
  if (lower.endsWith('.xls')) return 'XLS'
  return 'CSV'
}

export function validateUploadFile(file: File): FileValidationResult {
  const lowerName = file.name.toLowerCase()
  const hasValidExt = SUPPORTED_FILE_FORMATS.some((fmt) =>
    lowerName.endsWith(fmt.ext),
  )

  if (!hasValidExt) {
    return {
      valid: false,
      error: `Unsupported file format "${file.name}". Please upload a .csv, .xlsx, or .xls file.`,
    }
  }

  if (file.size === 0) {
    return {
      valid: false,
      error: `The file "${file.name}" is empty (0 bytes). Select a file containing business records.`,
    }
  }

  if (file.size > MAX_UPLOAD_SIZE_BYTES) {
    return {
      valid: false,
      error: `File size (${formatFileSize(file.size)}) exceeds the ${MAX_UPLOAD_SIZE_LABEL} maximum limit.`,
    }
  }

  return { valid: true }
}
