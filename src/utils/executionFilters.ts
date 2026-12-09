import type { ExecutionLogRecord, TriggerType } from '../data/mockExecutions'
import type { ExecutionStatus } from '../types'

export type DateRangeFilter = 'all' | '24h' | '7d' | '30d'
export type SortDirection = 'newest' | 'oldest'

export interface ExecutionFilterCriteria {
  search: string
  status: 'all' | ExecutionStatus
  triggerType: 'all' | TriggerType
  dateRange: DateRangeFilter
  sortDirection: SortDirection
}

const DAY_MS = 24 * 60 * 60 * 1000

const DATE_RANGE_WINDOWS: Record<Exclude<DateRangeFilter, 'all'>, number> = {
  '24h': DAY_MS,
  '7d': 7 * DAY_MS,
  '30d': 30 * DAY_MS,
}

export function filterAndSortExecutions(
  records: ExecutionLogRecord[],
  criteria: ExecutionFilterCriteria,
  referenceNowMs: number,
): ExecutionLogRecord[] {
  const query = criteria.search.trim().toLowerCase()

  const filtered = records.filter((record) => {
    if (criteria.status !== 'all' && record.status !== criteria.status) {
      return false
    }

    if (
      criteria.triggerType !== 'all' &&
      record.triggerType !== criteria.triggerType
    ) {
      return false
    }

    if (criteria.dateRange !== 'all') {
      const windowMs = DATE_RANGE_WINDOWS[criteria.dateRange]
      if (referenceNowMs - record.startTimestamp > windowMs) {
        return false
      }
    }

    if (query) {
      const matchesId = record.id.toLowerCase().includes(query)
      const matchesName = record.workflowName.toLowerCase().includes(query)
      if (!matchesId && !matchesName) {
        return false
      }
    }

    return true
  })

  return [...filtered].sort((a, b) =>
    criteria.sortDirection === 'newest'
      ? b.startTimestamp - a.startTimestamp
      : a.startTimestamp - b.startTimestamp,
  )
}
