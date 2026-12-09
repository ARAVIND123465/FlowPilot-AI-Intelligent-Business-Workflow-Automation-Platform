export type WorkspaceFileType = 'CSV' | 'XLS' | 'XLSX'
export type WorkspaceFileStatus = 'Processed' | 'Processing' | 'Failed'

export interface WorkspaceFileRecord {
  id: string
  name: string
  fileType: WorkspaceFileType
  fileSize: string
  uploadedBy: string
  uploadDate: string
  uploadTimestamp: number
  status: WorkspaceFileStatus
  relatedWorkflow: string
  recordCount: number
  processingSummary: string
  validationErrors: string[]
}

const HOUR_MS = 60 * 60 * 1000
const DAY_MS = 24 * HOUR_MS
const BASE_TIME = Date.now()

export const MOCK_WORKSPACE_FILES: WorkspaceFileRecord[] = [
  {
    id: 'file-201',
    name: 'december_orders.csv',
    fileType: 'CSV',
    fileSize: '3.4 MB',
    uploadedBy: 'Alex Morgan',
    uploadDate: 'Today, 02:15 PM',
    uploadTimestamp: BASE_TIME - 1 * HOUR_MS,
    status: 'Processed',
    relatedWorkflow: 'Order Processing Automation',
    recordCount: 12480,
    processingSummary:
      'All 12,480 order rows passed schema validation across 7 expected columns and were routed to Order Processing Automation.',
    validationErrors: [],
  },
  {
    id: 'file-202',
    name: 'customer_records.xlsx',
    fileType: 'XLSX',
    fileSize: '5.8 MB',
    uploadedBy: 'Priya Nair',
    uploadDate: 'Today, 11:40 AM',
    uploadTimestamp: BASE_TIME - 4 * HOUR_MS,
    status: 'Processed',
    relatedWorkflow: 'Customer Email Notifications',
    recordCount: 18920,
    processingSummary:
      'Workbook sheet "Active_Customers" parsed cleanly. 18,920 contact records verified with zero duplicate keys.',
    validationErrors: [],
  },
  {
    id: 'file-203',
    name: 'monthly_sales_report.xlsx',
    fileType: 'XLSX',
    fileSize: '2.1 MB',
    uploadedBy: 'Daniel Cho',
    uploadDate: 'Today, 09:20 AM',
    uploadTimestamp: BASE_TIME - 6 * HOUR_MS,
    status: 'Processing',
    relatedWorkflow: 'Daily Sales Report',
    recordCount: 6410,
    processingSummary:
      'Currently validating SKU pricing columns and aggregating regional revenue subtotals (stage 2 of 3).',
    validationErrors: [],
  },
  {
    id: 'file-204',
    name: 'pending_orders.csv',
    fileType: 'CSV',
    fileSize: '1.2 MB',
    uploadedBy: 'Alex Morgan',
    uploadDate: 'Yesterday, 04:50 PM',
    uploadTimestamp: BASE_TIME - 1 * DAY_MS - 3 * HOUR_MS,
    status: 'Failed',
    relatedWorkflow: 'Invoice Generation',
    recordCount: 3180,
    processingSummary:
      'Validation halted after scanning 3,180 rows due to missing required email and date values.',
    validationErrors: [
      'Row 142: Missing required value in column "customer_email".',
      'Row 289: Invalid date format in "order_date" (expected YYYY-MM-DD, found "12/32/2026").',
      'Row 511: Negative integer (-4) found in "quantity" column.',
    ],
  },
  {
    id: 'file-205',
    name: 'invoice_data.xlsx',
    fileType: 'XLSX',
    fileSize: '4.6 MB',
    uploadedBy: 'Elena Rostova',
    uploadDate: '3 days ago',
    uploadTimestamp: BASE_TIME - 3 * DAY_MS,
    status: 'Processed',
    relatedWorkflow: 'Invoice Generation',
    recordCount: 9840,
    processingSummary:
      'Processed 9,840 invoice rows and synced reconciled ledger totals without discrepancies.',
    validationErrors: [],
  },
  {
    id: 'file-206',
    name: 'legacy_vendor_sheet.xls',
    fileType: 'XLS',
    fileSize: '920 KB',
    uploadedBy: 'Marcus Vance',
    uploadDate: '9 days ago',
    uploadTimestamp: BASE_TIME - 9 * DAY_MS,
    status: 'Failed',
    relatedWorkflow: 'Vendor Reconciliation Pipeline',
    recordCount: 1420,
    processingSummary:
      'Legacy XLS workbook rejected during header inspection because required columns could not be mapped.',
    validationErrors: [
      'Header mismatch: Expected column "unit_price" was not found in Sheet1.',
      'Row 18: Currency symbol "$" detected inside numeric "unit_price" fallback.',
    ],
  },
]
