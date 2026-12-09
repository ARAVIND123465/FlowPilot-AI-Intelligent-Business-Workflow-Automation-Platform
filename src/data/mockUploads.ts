import type { UploadedFileRecord } from '../types'

export const MAX_UPLOAD_SIZE_BYTES = 10 * 1024 * 1024 // 10 MB
export const MAX_UPLOAD_SIZE_LABEL = '10 MB'

export const SUPPORTED_FILE_FORMATS = [
  { ext: '.csv', label: 'CSV', mimeHint: 'Comma-separated values' },
  { ext: '.xlsx', label: 'XLSX', mimeHint: 'Excel Workbook' },
  { ext: '.xls', label: 'XLS', mimeHint: 'Excel 97-2003' },
] as const

export const EXPECTED_BUSINESS_COLUMNS = [
  'order_id',
  'customer_name',
  'customer_email',
  'product_name',
  'quantity',
  'unit_price',
  'order_date',
] as const

export const MOCK_UPLOAD_HISTORY: UploadedFileRecord[] = [
  {
    id: 'upl-1042',
    name: 'q4_enterprise_orders_2026.csv',
    size: '4.2 MB',
    type: 'CSV',
    uploadedAt: 'Dec 09, 2026 · 10:14 AM',
    uploadedBy: 'Alex Morgan',
    rows: 14280,
    status: 'processed',
  },
  {
    id: 'upl-1041',
    name: 'emea_retail_fulfillment.xlsx',
    size: '6.8 MB',
    type: 'Excel',
    uploadedAt: 'Dec 09, 2026 · 08:45 AM',
    uploadedBy: 'Priya Nair',
    rows: 22410,
    status: 'processing',
  },
  {
    id: 'upl-1040',
    name: 'apac_partner_orders_dec.xls',
    size: '1.9 MB',
    type: 'Excel',
    uploadedAt: 'Dec 08, 2026 · 05:32 PM',
    uploadedBy: 'Daniel Cho',
    rows: 5190,
    status: 'processed',
  },
  {
    id: 'upl-1039',
    name: 'legacy_vendor_import_err.csv',
    size: '3.1 MB',
    type: 'CSV',
    uploadedAt: 'Dec 08, 2026 · 02:18 PM',
    uploadedBy: 'Alex Morgan',
    rows: 0,
    status: 'failed',
  },
  {
    id: 'upl-1038',
    name: 'north_america_backorders.csv',
    size: '840 KB',
    type: 'CSV',
    uploadedAt: 'Dec 07, 2026 · 11:05 AM',
    uploadedBy: 'Elena Rostova',
    rows: 2645,
    status: 'processed',
  },
]
