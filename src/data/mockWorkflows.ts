export type WorkflowStatus = 'Active' | 'Draft' | 'Paused'
export type WorkflowTrigger = 'Manual' | 'File Upload' | 'New Order'

export interface WorkflowStepSample {
  id: string
  title: string
  detail: string
}

export interface WorkflowRecord {
  id: string
  name: string
  description: string
  trigger: WorkflowTrigger
  status: WorkflowStatus
  lastRun: string
  lastRunSummary: string
  successRate: number | null
  lastUpdated: string
  updatedTimestamp: number
  steps: WorkflowStepSample[]
}

const HOUR_MS = 60 * 60 * 1000
const DAY_MS = 24 * HOUR_MS
const BASE_TIME = Date.now()

export const DEFAULT_WORKFLOW_STEPS: WorkflowStepSample[] = [
  {
    id: 'step-1',
    title: 'Receive new order',
    detail: 'Capture incoming trigger payload and normalize order fields.',
  },
  {
    id: 'step-2',
    title: 'Validate order information',
    detail: 'Verify required customer, SKU, quantity, and pricing rules.',
  },
  {
    id: 'step-3',
    title: 'Check inventory',
    detail: 'Confirm stock availability across regional fulfillment hubs.',
  },
  {
    id: 'step-4',
    title: 'Generate invoice',
    detail: 'Prepare structured invoice summary for finance ledger.',
  },
  {
    id: 'step-5',
    title: 'Send customer confirmation',
    detail: 'Dispatch automated order receipt and tracking status.',
  },
]

export const MOCK_WORKFLOWS: WorkflowRecord[] = [
  {
    id: 'wf-101',
    name: 'Order Processing Automation',
    description:
      'End-to-end order validation, inventory reservation, and invoice creation pipeline.',
    trigger: 'New Order',
    status: 'Active',
    lastRun: '12 mins ago',
    lastRunSummary: 'Processed 184 orders in 3.8s without validation errors.',
    successRate: 98.6,
    lastUpdated: 'Today, 02:45 PM',
    updatedTimestamp: BASE_TIME - 30 * 60 * 1000,
    steps: DEFAULT_WORKFLOW_STEPS,
  },
  {
    id: 'wf-102',
    name: 'Customer Email Notifications',
    description:
      'Send branded order confirmations, shipping updates, and receipt emails automatically.',
    trigger: 'New Order',
    status: 'Active',
    lastRun: '28 mins ago',
    lastRunSummary: 'Delivered 92 transactional emails via workspace template.',
    successRate: 99.4,
    lastUpdated: 'Today, 01:15 PM',
    updatedTimestamp: BASE_TIME - 2 * HOUR_MS,
    steps: [
      {
        id: 'step-1',
        title: 'Receive new order',
        detail: 'Listen for newly confirmed customer order events.',
      },
      {
        id: 'step-2',
        title: 'Validate recipient email',
        detail: 'Check email syntax and opt-in notification preferences.',
      },
      {
        id: 'step-3',
        title: 'Render order summary template',
        detail: 'Populate order_id, line items, and estimated ship window.',
      },
      {
        id: 'step-4',
        title: 'Send customer confirmation',
        detail: 'Queue confirmation message and record delivery timestamp.',
      },
    ],
  },
  {
    id: 'wf-103',
    name: 'Invoice Generation',
    description:
      'Transform uploaded CSV and Excel order batches into reconciled billing records.',
    trigger: 'File Upload',
    status: 'Active',
    lastRun: '2 hours ago',
    lastRunSummary: 'Processed q4_enterprise_orders_2026.csv (14,280 records).',
    successRate: 96.8,
    lastUpdated: 'Today, 11:20 AM',
    updatedTimestamp: BASE_TIME - 4 * HOUR_MS,
    steps: [
      {
        id: 'step-1',
        title: 'Ingest uploaded spreadsheet',
        detail: 'Stage CSV or Excel file dropped in Upload Data.',
      },
      {
        id: 'step-2',
        title: 'Validate billing columns',
        detail: 'Check order_id, quantity, unit_price, and customer_email.',
      },
      {
        id: 'step-3',
        title: 'Calculate tax & line totals',
        detail: 'Apply regional tax rules and currency rounding.',
      },
      {
        id: 'step-4',
        title: 'Generate invoice',
        detail: 'Produce batch invoice records for Finance Operations.',
      },
    ],
  },
  {
    id: 'wf-104',
    name: 'Failed Order Alert',
    description:
      'Escalate high-value orders failing schema or payment verification to ops leads.',
    trigger: 'New Order',
    status: 'Paused',
    lastRun: 'Yesterday, 06:10 PM',
    lastRunSummary: 'Paused during threshold tuning; last run flagged 3 orders.',
    successRate: 91.2,
    lastUpdated: 'Yesterday, 06:30 PM',
    updatedTimestamp: BASE_TIME - 1 * DAY_MS,
    steps: [
      {
        id: 'step-1',
        title: 'Detect failed order event',
        detail: 'Capture order records flagged with validation or stock errors.',
      },
      {
        id: 'step-2',
        title: 'Classify severity tier',
        detail: 'Prioritize enterprise orders exceeding $5,000 total value.',
      },
      {
        id: 'step-3',
        title: 'Dispatch escalation alert',
        detail: 'Notify regional operations queue with Execution ID.',
      },
    ],
  },
  {
    id: 'wf-105',
    name: 'Daily Sales Report',
    description:
      'Compile daily revenue totals, top SKUs, and fulfillment metrics on demand.',
    trigger: 'Manual',
    status: 'Active',
    lastRun: 'Dec 08, 2026',
    lastRunSummary: 'Generated executive summary for 2,645 completed orders.',
    successRate: 100,
    lastUpdated: '2 days ago',
    updatedTimestamp: BASE_TIME - 2 * DAY_MS,
    steps: [
      {
        id: 'step-1',
        title: 'Aggregate daily order ledger',
        detail: 'Collect verified transactions across all active regions.',
      },
      {
        id: 'step-2',
        title: 'Compute SKU performance',
        detail: 'Rank top-performing products and average order value.',
      },
      {
        id: 'step-3',
        title: 'Publish daily summary',
        detail: 'Store report snapshot for leadership review.',
      },
    ],
  },
  {
    id: 'wf-106',
    name: 'Vendor Reconciliation Pipeline',
    description:
      'Cross-check uploaded supplier settlement sheets against approved purchase orders.',
    trigger: 'File Upload',
    status: 'Draft',
    lastRun: 'Never run',
    lastRunSummary: 'Draft configuration — awaiting activation.',
    successRate: null,
    lastUpdated: '3 days ago',
    updatedTimestamp: BASE_TIME - 3 * DAY_MS,
    steps: [
      {
        id: 'step-1',
        title: 'Receive supplier spreadsheet',
        detail: 'Trigger when a vendor reconciliation XLSX file is uploaded.',
      },
      {
        id: 'step-2',
        title: 'Validate PO numbers',
        detail: 'Match supplier invoice rows against internal PO records.',
      },
      {
        id: 'step-3',
        title: 'Flag price variances',
        detail: 'Highlight discrepancies exceeding 2% tolerance.',
      },
    ],
  },
  {
    id: 'wf-107',
    name: 'Quarterly Compliance Export',
    description:
      'Package audited workflow logs and record summaries for quarterly compliance review.',
    trigger: 'Manual',
    status: 'Paused',
    lastRun: 'Dec 01, 2026',
    lastRunSummary: 'Completed Q4 pre-audit dry run (4,910 entries).',
    successRate: 97.5,
    lastUpdated: '6 days ago',
    updatedTimestamp: BASE_TIME - 6 * DAY_MS,
    steps: [
      {
        id: 'step-1',
        title: 'Collect audit window runs',
        detail: 'Gather execution summaries for selected quarter.',
      },
      {
        id: 'step-2',
        title: 'Verify signature hashes',
        detail: 'Ensure all log entries remain intact.',
      },
      {
        id: 'step-3',
        title: 'Generate compliance bundle',
        detail: 'Export structured report package.',
      },
    ],
  },
]
