import type {
  WorkflowRecord,
  WorkflowStatus,
  WorkflowTrigger,
} from '../data/mockWorkflows'

export type WorkflowSortBy = 'recent' | 'name'

export interface WorkflowFilterCriteria {
  search: string
  status: 'All' | WorkflowStatus
  trigger: 'All' | WorkflowTrigger
  sortBy: WorkflowSortBy
}

export function filterAndSortWorkflows(
  workflows: WorkflowRecord[],
  criteria: WorkflowFilterCriteria,
): WorkflowRecord[] {
  const query = criteria.search.trim().toLowerCase()

  const filtered = workflows.filter((wf) => {
    if (criteria.status !== 'All' && wf.status !== criteria.status) {
      return false
    }

    if (criteria.trigger !== 'All' && wf.trigger !== criteria.trigger) {
      return false
    }

    if (query) {
      const matchesName = wf.name.toLowerCase().includes(query)
      const matchesDesc = wf.description.toLowerCase().includes(query)
      if (!matchesName && !matchesDesc) {
        return false
      }
    }

    return true
  })

  return [...filtered].sort((a, b) => {
    if (criteria.sortBy === 'name') {
      return a.name.localeCompare(b.name)
    }
    return b.updatedTimestamp - a.updatedTimestamp
  })
}
