import type { ExecutionStatus } from '../types'

export type TriggerType = 'Scheduled' | 'Manual' | 'Webhook' | 'File Upload'

export interface ExecutionStepLog {
  id: string
  name: string
  status: 'completed' | 'failed' | 'running' | 'skipped'
  duration: string
  detail: string
}

export interface ExecutionErrorInfo {
  code: string
  failedStep: string
  message: string
  hint: string
}

export interface ExecutionLogRecord {
  id: string
  workflowName: string
  triggerType: TriggerType
  status: ExecutionStatus
  recordsProcessed: number
  startTimestamp: number
  startTime: string
  completionTime: string
  duration: string
  triggeredBy: string
  steps: ExecutionStepLog[]
  errorDetail?: ExecutionErrorInfo
}

const HOUR_MS = 60 * 60 * 1000
const DAY_MS = 24 * HOUR_MS
const BASE_TIME = Date.now()

function formatTimestamp(ms: number): string {
  return new Intl.DateTimeFormat('en-US', {
    month: 'short',
    day: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(ms))
}

export const MOCK_EXECUTIONS: ExecutionLogRecord[] = [
  {
    id: 'EX-9482',
    workflowName: 'Employee Onboarding Sync',
    triggerType: 'Scheduled',
    status: 'running',
    recordsProcessed: 312,
    startTimestamp: BASE_TIME - 18 * 60 * 1000,
    startTime: formatTimestamp(BASE_TIME - 18 * 60 * 1000),
    completionTime: 'In progress...',
    duration: '14.2s',
    triggeredBy: 'Cron Scheduler (15m)',
    steps: [
      {
        id: 'st-1',
        name: 'Fetch HRIS Directory Delta',
        status: 'completed',
        duration: '1.8s',
        detail: 'Retrieved 312 updated employee records from Workday connector.',
      },
      {
        id: 'st-2',
        name: 'Normalize Department & Role Mapping',
        status: 'completed',
        duration: '2.1s',
        detail: 'Validated cost center codes and workspace role assignments.',
      },
      {
        id: 'st-3',
        name: 'Provision Workspace Permissions',
        status: 'running',
        duration: '10.3s',
        detail: 'Applying RBAC policies across 4 regional groups...',
      },
    ],
  },
  {
    id: 'EX-9481',
    workflowName: 'Q4 Invoice Approval Pipeline',
    triggerType: 'File Upload',
    status: 'success',
    recordsProcessed: 14280,
    startTimestamp: BASE_TIME - 2 * HOUR_MS,
    startTime: formatTimestamp(BASE_TIME - 2 * HOUR_MS),
    completionTime: formatTimestamp(BASE_TIME - 2 * HOUR_MS + 4200),
    duration: '4.2s',
    triggeredBy: 'Alex Morgan (q4_enterprise_orders_2026.csv)',
    steps: [
      {
        id: 'st-1',
        name: 'Ingest CSV Batch',
        status: 'completed',
        duration: '0.9s',
        detail: 'Parsed 14,280 rows across 7 validated business columns.',
      },
      {
        id: 'st-2',
        name: 'Detect Duplicate Order IDs',
        status: 'completed',
        duration: '1.4s',
        detail: '0 duplicate order_id entries found.',
      },
      {
        id: 'st-3',
        name: 'Route Tier-1 Finance Approvals',
        status: 'completed',
        duration: '1.9s',
        detail: 'Dispatched 18 high-value approval notifications to Finance Ops.',
      },
    ],
  },
  {
    id: 'EX-9480',
    workflowName: 'SAP Vendor Sync',
    triggerType: 'File Upload',
    status: 'failed',
    recordsProcessed: 412,
    startTimestamp: BASE_TIME - 5 * HOUR_MS,
    startTime: formatTimestamp(BASE_TIME - 5 * HOUR_MS),
    completionTime: formatTimestamp(BASE_TIME - 5 * HOUR_MS + 2840),
    duration: '2.84s',
    triggeredBy: 'Alex Morgan (legacy_vendor_import_err.csv)',
    steps: [
      {
        id: 'st-1',
        name: 'Read Uploaded Dataset',
        status: 'completed',
        duration: '0.6s',
        detail: 'Loaded 1,250 vendor records from staging storage.',
      },
      {
        id: 'st-2',
        name: 'Validate Required Tax Schema',
        status: 'failed',
        duration: '2.24s',
        detail: 'Schema validation aborted on row 412 due to missing customer_email value.',
      },
      {
        id: 'st-3',
        name: 'Push Batch to SAP ERP',
        status: 'skipped',
        duration: '0ms',
        detail: 'Skipped because previous validation step failed.',
      },
    ],
    errorDetail: {
      code: 'ERR_SCHEMA_MISMATCH',
      failedStep: 'Validate Required Tax Schema',
      message:
        'Missing required field "customer_email" at row 412. Strict schema enforcement halted downstream ERP sync.',
      hint: 'Verify all 7 expected columns contain non-empty values and re-run the workflow.',
    },
  },
  {
    id: 'EX-9479',
    workflowName: 'CRM Lead Enrichment Sync',
    triggerType: 'Webhook',
    status: 'success',
    recordsProcessed: 860,
    startTimestamp: BASE_TIME - 8 * HOUR_MS,
    startTime: formatTimestamp(BASE_TIME - 8 * HOUR_MS),
    completionTime: formatTimestamp(BASE_TIME - 8 * HOUR_MS + 940),
    duration: '940ms',
    triggeredBy: 'HubSpot Webhook',
    steps: [
      {
        id: 'st-1',
        name: 'Verify Webhook Signature',
        status: 'completed',
        duration: '80ms',
        detail: 'HMAC signature verified for workspace tenant.',
      },
      {
        id: 'st-2',
        name: 'Enrich Company Firmographics',
        status: 'completed',
        duration: '610ms',
        detail: 'Matched 860 inbound leads with industry & headcount metadata.',
      },
      {
        id: 'st-3',
        name: 'Update Regional Territory Routing',
        status: 'completed',
        duration: '250ms',
        detail: 'Assigned leads across EMEA and North America queues.',
      },
    ],
  },
  {
    id: 'EX-9478',
    workflowName: 'EMEA Retail Fulfillment',
    triggerType: 'Manual',
    status: 'running',
    recordsProcessed: 1850,
    startTimestamp: BASE_TIME - 10 * HOUR_MS,
    startTime: formatTimestamp(BASE_TIME - 10 * HOUR_MS),
    completionTime: 'In progress...',
    duration: '19.5s',
    triggeredBy: 'Priya Nair',
    steps: [
      {
        id: 'st-1',
        name: 'Extract Excel Workbook',
        status: 'completed',
        duration: '3.1s',
        detail: 'Loaded emea_retail_fulfillment.xlsx (22,410 total rows).',
      },
      {
        id: 'st-2',
        name: 'Reserve Warehouse Inventory',
        status: 'running',
        duration: '16.4s',
        detail: 'Synchronizing SKU stock locks with Frankfurt fulfillment hub...',
      },
    ],
  },
  {
    id: 'EX-9477',
    workflowName: 'Daily Revenue Reconciliation',
    triggerType: 'Scheduled',
    status: 'success',
    recordsProcessed: 9420,
    startTimestamp: BASE_TIME - 1 * DAY_MS - 3 * HOUR_MS,
    startTime: formatTimestamp(BASE_TIME - 1 * DAY_MS - 3 * HOUR_MS),
    completionTime: formatTimestamp(BASE_TIME - 1 * DAY_MS - 3 * HOUR_MS + 6100),
    duration: '6.1s',
    triggeredBy: 'Daily Close Schedule (00:00 UTC)',
    steps: [
      {
        id: 'st-1',
        name: 'Aggregate Stripe & Invoice Ledgers',
        status: 'completed',
        duration: '2.4s',
        detail: 'Collected 9,420 settlement transactions.',
      },
      {
        id: 'st-2',
        name: 'Cross-Check Currency Conversions',
        status: 'completed',
        duration: '1.9s',
        detail: 'All USD, EUR, and GBP balances reconciled within 0.00 tolerance.',
      },
      {
        id: 'st-3',
        name: 'Publish Audit Summary',
        status: 'completed',
        duration: '1.8s',
        detail: 'Archived signed report to workspace ledger.',
      },
    ],
  },
  {
    id: 'EX-9476',
    workflowName: 'Customer Churn Alerting',
    triggerType: 'Webhook',
    status: 'failed',
    recordsProcessed: 120,
    startTimestamp: BASE_TIME - 3 * DAY_MS,
    startTime: formatTimestamp(BASE_TIME - 3 * DAY_MS),
    completionTime: formatTimestamp(BASE_TIME - 3 * DAY_MS + 5100),
    duration: '5.1s',
    triggeredBy: 'Billing Telemetry Hook',
    steps: [
      {
        id: 'st-1',
        name: 'Evaluate Usage Drop Thresholds',
        status: 'completed',
        duration: '1.2s',
        detail: 'Flagged 120 enterprise accounts below 30% weekly utilization.',
      },
      {
        id: 'st-2',
        name: 'Dispatch Slack CSM Escalation',
        status: 'failed',
        duration: '3.9s',
        detail: 'Remote endpoint returned HTTP 401 Unauthorized for #cs-escalations.',
      },
    ],
    errorDetail: {
      code: 'ERR_WEBHOOK_AUTH_401',
      failedStep: 'Dispatch Slack CSM Escalation',
      message:
        'Slack Bot Token expired or lacked chat:write scope for channel #cs-escalations.',
      hint: 'Reconnect the Slack integration token under Tools > Integrations and retry.',
    },
  },
  {
    id: 'EX-9475',
    workflowName: 'APAC Partner Order Routing',
    triggerType: 'File Upload',
    status: 'success',
    recordsProcessed: 5190,
    startTimestamp: BASE_TIME - 5 * DAY_MS,
    startTime: formatTimestamp(BASE_TIME - 5 * DAY_MS),
    completionTime: formatTimestamp(BASE_TIME - 5 * DAY_MS + 3400),
    duration: '3.4s',
    triggeredBy: 'Daniel Cho (apac_partner_orders_dec.xls)',
    steps: [
      {
        id: 'st-1',
        name: 'Parse XLS Workbook',
        status: 'completed',
        duration: '1.1s',
        detail: 'Validated 5,190 APAC order rows.',
      },
      {
        id: 'st-2',
        name: 'Assign Regional Distributors',
        status: 'completed',
        duration: '2.3s',
        detail: 'Routed orders to Singapore, Tokyo, and Sydney partners.',
      },
    ],
  },
  {
    id: 'EX-9474',
    workflowName: 'Payroll Compliance Audit',
    triggerType: 'Scheduled',
    status: 'success',
    recordsProcessed: 2480,
    startTimestamp: BASE_TIME - 11 * DAY_MS,
    startTime: formatTimestamp(BASE_TIME - 11 * DAY_MS),
    completionTime: formatTimestamp(BASE_TIME - 11 * DAY_MS + 4800),
    duration: '4.8s',
    triggeredBy: 'Weekly Compliance Cron',
    steps: [
      {
        id: 'st-1',
        name: 'Verify Overtime & Tax Withholding',
        status: 'completed',
        duration: '2.9s',
        detail: 'Audited 2,480 payroll records with zero policy exceptions.',
      },
      {
        id: 'st-2',
        name: 'Generate Compliance Attestation',
        status: 'completed',
        duration: '1.9s',
        detail: 'Stored immutable audit receipt in workspace vault.',
      },
    ],
  },
  {
    id: 'EX-9473',
    workflowName: 'North America Backorder Recovery',
    triggerType: 'Manual',
    status: 'success',
    recordsProcessed: 2645,
    startTimestamp: BASE_TIME - 18 * DAY_MS,
    startTime: formatTimestamp(BASE_TIME - 18 * DAY_MS),
    completionTime: formatTimestamp(BASE_TIME - 18 * DAY_MS + 2700),
    duration: '2.7s',
    triggeredBy: 'Elena Rostova',
    steps: [
      {
        id: 'st-1',
        name: 'Load Backorder CSV',
        status: 'completed',
        duration: '0.8s',
        detail: 'Imported north_america_backorders.csv (2,645 records).',
      },
      {
        id: 'st-2',
        name: 'Trigger Customer ETA Notifications',
        status: 'completed',
        duration: '1.9s',
        detail: 'Queued updated shipping windows for 2,645 orders.',
      },
    ],
  },
  {
    id: 'EX-9472',
    workflowName: 'Legacy ERP Stock Sync',
    triggerType: 'Scheduled',
    status: 'failed',
    recordsProcessed: 0,
    startTimestamp: BASE_TIME - 24 * DAY_MS,
    startTime: formatTimestamp(BASE_TIME - 24 * DAY_MS),
    completionTime: formatTimestamp(BASE_TIME - 24 * DAY_MS + 12000),
    duration: '12.0s',
    triggeredBy: 'Hourly Inventory Cron',
    steps: [
      {
        id: 'st-1',
        name: 'Connect to ERP Gateway',
        status: 'failed',
        duration: '12.0s',
        detail: 'Connection timed out after 12,000ms awaiting upstream ERP response.',
      },
    ],
    errorDetail: {
      code: 'ERR_UPSTREAM_TIMEOUT',
      failedStep: 'Connect to ERP Gateway',
      message:
        'Upstream warehouse ERP endpoint did not respond within the 12s timeout window.',
      hint: 'Check ERP gateway maintenance status or trigger a manual re-run.',
    },
  },
  {
    id: 'EX-9471',
    workflowName: 'Partner SLA Digest',
    triggerType: 'Scheduled',
    status: 'success',
    recordsProcessed: 640,
    startTimestamp: BASE_TIME - 28 * DAY_MS,
    startTime: formatTimestamp(BASE_TIME - 28 * DAY_MS),
    completionTime: formatTimestamp(BASE_TIME - 28 * DAY_MS + 1650),
    duration: '1.65s',
    triggeredBy: 'Monthly SLA Cron',
    steps: [
      {
        id: 'st-1',
        name: 'Compile Partner SLA Metrics',
        status: 'completed',
        duration: '1.1s',
        detail: 'Calculated 99.4% SLA adherence across 640 partner shipments.',
      },
      {
        id: 'st-2',
        name: 'Deliver Executive Digest',
        status: 'completed',
        duration: '550ms',
        detail: 'Sent summary to Operations Leadership distribution list.',
      },
    ],
  },
]
