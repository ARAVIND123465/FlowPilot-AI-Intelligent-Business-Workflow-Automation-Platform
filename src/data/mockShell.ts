import type { WorkspaceOption } from '../types'

export interface ShellNotification {
  id: string
  title: string
  detail: string
  time: string
  read: boolean
  severity: 'info' | 'success' | 'error'
  href: string
}

export const MOCK_WORKSPACES: WorkspaceOption[] = [
  {
    id: 'ws-acme-prod',
    name: 'Acme Operations',
    plan: 'Enterprise',
    region: 'US-East',
  },
  {
    id: 'ws-acme-eu',
    name: 'Acme Europe Ops',
    plan: 'Enterprise',
    region: 'EU-Central',
  },
  {
    id: 'ws-sandbox',
    name: 'Automation Sandbox',
    plan: 'Staging',
    region: 'US-West',
  },
]

export const MOCK_NOTIFICATIONS: ShellNotification[] = [
  {
    id: 'notif-1',
    title: 'Execution #EX-9481 failed',
    detail: 'SAP Vendor Sync encountered a schema mismatch on row 412.',
    time: '6 mins ago',
    read: false,
    severity: 'error',
    href: '/executions',
  },
  {
    id: 'notif-2',
    title: 'Dataset ingestion completed',
    detail: 'q4_revenue_reconciliation.csv (14,280 rows) validated successfully.',
    time: '24 mins ago',
    read: false,
    severity: 'success',
    href: '/files',
  },
  {
    id: 'notif-3',
    title: 'New member joined workspace',
    detail: 'Priya Nair accepted the Operator role invitation.',
    time: '2 hours ago',
    read: true,
    severity: 'info',
    href: '/settings',
  },
]

export interface QuickSearchItem {
  id: string
  label: string
  category: 'Navigation' | 'Workflow' | 'Action'
  href: string
}

export const QUICK_SEARCH_ITEMS: QuickSearchItem[] = [
  { id: 'nav-overview', label: 'Overview Dashboard', category: 'Navigation', href: '/dashboard' },
  { id: 'nav-workflows', label: 'Workflows Catalog', category: 'Navigation', href: '/workflows' },
  { id: 'nav-upload', label: 'Upload Data (CSV / Excel)', category: 'Action', href: '/upload' },
  { id: 'nav-files', label: 'Uploaded Files Repository', category: 'Navigation', href: '/files' },
  { id: 'nav-executions', label: 'Execution History & Logs', category: 'Navigation', href: '/executions' },
  { id: 'nav-integrations', label: 'Connected Integrations', category: 'Navigation', href: '/integrations' },
  { id: 'nav-settings', label: 'Workspace Settings & Members', category: 'Navigation', href: '/settings' },
  { id: 'wf-invoice', label: 'Invoice Reconciliation Pipeline', category: 'Workflow', href: '/executions' },
  { id: 'wf-crm', label: 'CRM Lead Enrichment Sync', category: 'Workflow', href: '/workflows' },
]
