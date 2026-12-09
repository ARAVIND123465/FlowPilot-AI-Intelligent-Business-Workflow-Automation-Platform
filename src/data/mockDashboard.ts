import type { ExecutionStatus } from '../types'

export interface DashboardExecutionRow {
  id: string
  workflowName: string
  status: ExecutionStatus
  duration: string
  trigger: 'Scheduled' | 'Manual' | 'Webhook' | 'File Upload'
  timestamp: string
}

export interface AnalyticsPoint {
  day: string
  primary: number
  secondary: number
  tertiary: number
}

export interface ActivityFeedItem {
  id: string
  categoryLabel: string
  title: string
  time: string
  tone: 'emerald' | 'sky' | 'amber' | 'rose' | 'violet'
}

export const DASHBOARD_EXECUTIONS: DashboardExecutionRow[] = [
  {
    id: 'EX-9482',
    workflowName: 'Employee Sync',
    status: 'running',
    duration: '620ms',
    trigger: 'Scheduled',
    timestamp: 'Oct 12, 09:42',
  },
  {
    id: 'EX-9481',
    workflowName: 'Invoice Approval',
    status: 'success',
    duration: '4,200ms',
    trigger: 'Manual',
    timestamp: 'Oct 12, 09:38',
  },
  {
    id: 'EX-9480',
    workflowName: 'Employee Sync',
    status: 'success',
    duration: '1,100ms',
    trigger: 'Webhook',
    timestamp: 'Oct 12, 09:35',
  },
  {
    id: 'EX-9479',
    workflowName: 'SAP Vendor Sync',
    status: 'failed',
    duration: '2,840ms',
    trigger: 'File Upload',
    timestamp: 'Oct 12, 09:18',
  },
  {
    id: 'EX-9478',
    workflowName: 'CRM Lead Enrichment',
    status: 'success',
    duration: '940ms',
    trigger: 'Webhook',
    timestamp: 'Oct 12, 08:54',
  },
]

export const ANALYTICS_SERIES: Record<
  'workflows' | 'executions' | 'files',
  Record<'7d' | '14d', AnalyticsPoint[]>
> = {
  executions: {
    '7d': [
      { day: 'S', primary: 112, secondary: 74, tertiary: 48 },
      { day: 'M', primary: 148, secondary: 92, tertiary: 64 },
      { day: 'T', primary: 142, secondary: 108, tertiary: 52 },
      { day: 'W', primary: 214, secondary: 116, tertiary: 84 },
      { day: 'T', primary: 168, secondary: 96, tertiary: 71 },
      { day: 'F', primary: 162, secondary: 124, tertiary: 62 },
      { day: 'S', primary: 138, secondary: 88, tertiary: 79 },
    ],
    '14d': [
      { day: 'W1', primary: 890, secondary: 540, tertiary: 310 },
      { day: 'W2', primary: 940, secondary: 590, tertiary: 360 },
      { day: 'W3', primary: 1020, secondary: 620, tertiary: 410 },
      { day: 'W4', primary: 1284, secondary: 710, tertiary: 455 },
      { day: 'W5', primary: 1140, secondary: 675, tertiary: 398 },
      { day: 'W6', primary: 1210, secondary: 740, tertiary: 420 },
      { day: 'W7', primary: 1312, secondary: 785, tertiary: 470 },
    ],
  },
  workflows: {
    '7d': [
      { day: 'S', primary: 26, secondary: 18, tertiary: 10 },
      { day: 'M', primary: 29, secondary: 21, tertiary: 12 },
      { day: 'T', primary: 31, secondary: 22, tertiary: 14 },
      { day: 'W', primary: 35, secondary: 24, tertiary: 15 },
      { day: 'T', primary: 33, secondary: 23, tertiary: 13 },
      { day: 'F', primary: 34, secondary: 25, tertiary: 16 },
      { day: 'S', primary: 31, secondary: 22, tertiary: 14 },
    ],
    '14d': [
      { day: 'W1', primary: 22, secondary: 14, tertiary: 8 },
      { day: 'W2', primary: 25, secondary: 17, tertiary: 10 },
      { day: 'W3', primary: 28, secondary: 19, tertiary: 11 },
      { day: 'W4', primary: 31, secondary: 22, tertiary: 13 },
      { day: 'W5', primary: 30, secondary: 21, tertiary: 12 },
      { day: 'W6', primary: 34, secondary: 24, tertiary: 15 },
      { day: 'W7', primary: 36, secondary: 26, tertiary: 16 },
    ],
  },
  files: {
    '7d': [
      { day: 'S', primary: 18, secondary: 12, tertiary: 6 },
      { day: 'M', primary: 34, secondary: 24, tertiary: 11 },
      { day: 'T', primary: 29, secondary: 19, tertiary: 14 },
      { day: 'W', primary: 46, secondary: 31, tertiary: 18 },
      { day: 'T', primary: 38, secondary: 27, tertiary: 15 },
      { day: 'F', primary: 41, secondary: 29, tertiary: 16 },
      { day: 'S', primary: 24, secondary: 17, tertiary: 9 },
    ],
    '14d': [
      { day: 'W1', primary: 110, secondary: 72, tertiary: 34 },
      { day: 'W2', primary: 135, secondary: 88, tertiary: 42 },
      { day: 'W3', primary: 148, secondary: 96, tertiary: 48 },
      { day: 'W4', primary: 184, secondary: 118, tertiary: 56 },
      { day: 'W5', primary: 162, secondary: 104, tertiary: 51 },
      { day: 'W6', primary: 192, secondary: 126, tertiary: 60 },
      { day: 'W7', primary: 210, secondary: 138, tertiary: 64 },
    ],
  },
}

export const ACTIVITY_FEED: ActivityFeedItem[] = [
  {
    id: 'act-1',
    categoryLabel: 'Workflow completed',
    title: 'Invoice Approval Pipeline',
    time: '09:38',
    tone: 'emerald',
  },
  {
    id: 'act-2',
    categoryLabel: 'Dataset validated',
    title: 'q4_revenue_reconciliation.csv',
    time: '09:24',
    tone: 'sky',
  },
  {
    id: 'act-3',
    categoryLabel: 'Schema warning',
    title: 'Vendor Master Sheet (XLSX)',
    time: 'Oct 12',
    tone: 'amber',
  },
  {
    id: 'act-4',
    categoryLabel: 'Execution failed',
    title: 'SAP Vendor Sync (#EX-9479)',
    time: 'Oct 12',
    tone: 'rose',
  },
  {
    id: 'act-5',
    categoryLabel: 'Trigger updated',
    title: 'CRM Lead Enrichment Sync',
    time: 'Oct 11',
    tone: 'violet',
  },
]
