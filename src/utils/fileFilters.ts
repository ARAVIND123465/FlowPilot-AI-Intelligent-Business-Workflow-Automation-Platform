import type {
  WorkspaceFileRecord,
  WorkspaceFileStatus,
  WorkspaceFileType,
} from '../data/mockFiles'

export type FileDateRange = 'all' | '24h' | '7d' | '30d'
export type FileSortOrder = 'newest' | 'oldest'

export interface FileFilterCriteria {
  search: string
  fileType: 'All' | WorkspaceFileType
  status: 'All' | WorkspaceFileStatus
  dateRange: FileDateRange
  sortOrder: FileSortOrder
}

const DAY_MS = 24 * 60 * 60 * 1000

const DATE_WINDOWS: Record<Exclude<FileDateRange, 'all'>, number> = {
  '24h': DAY_MS,
  '7d': 7 * DAY_MS,
  '30d': 30 * DAY_MS,
}

export function filterAndSortFiles(
  files: WorkspaceFileRecord[],
  criteria: FileFilterCriteria,
  referenceNowMs: number,
): WorkspaceFileRecord[] {
  const query = criteria.search.trim().toLowerCase()

  const filtered = files.filter((file) => {
    if (criteria.fileType !== 'All' && file.fileType !== criteria.fileType) {
      return false
    }

    if (criteria.status !== 'All' && file.status !== criteria.status) {
      return false
    }

    if (criteria.dateRange !== 'all') {
      const windowMs = DATE_WINDOWS[criteria.dateRange]
      if (referenceNowMs - file.uploadTimestamp > windowMs) {
        return false
      }
    }

    if (query) {
      const matchesName = file.name.toLowerCase().includes(query)
      const matchesUser = file.uploadedBy.toLowerCase().includes(query)
      const matchesWorkflow = file.relatedWorkflow.toLowerCase().includes(query)
      if (!matchesName && !matchesUser && !matchesWorkflow) {
        return false
      }
    }

    return true
  })

  return [...filtered].sort((a, b) =>
    criteria.sortOrder === 'newest'
      ? b.uploadTimestamp - a.uploadTimestamp
      : a.uploadTimestamp - b.uploadTimestamp,
  )
}
