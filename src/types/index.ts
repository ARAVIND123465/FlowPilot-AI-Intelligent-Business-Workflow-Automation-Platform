export type ExecutionStatus = 'success' | 'failed' | 'running' | 'pending'

export type FileProcessingStatus = 'processed' | 'processing' | 'failed' | 'queued'

export type UserRole = 'Owner' | 'Admin' | 'Operator' | 'Viewer'

export interface WorkspaceOption {
  id: string
  name: string
  plan: string
  region: string
}

export interface ActivityItem {
  id: string
  title: string
  description: string
  timestamp: string
  status: ExecutionStatus
  actor: string
}

export interface ExecutionRecord {
  id: string
  workflowName: string
  status: ExecutionStatus
  startTime: string
  duration: string
  triggeredBy: string
  recordsProcessed: number
}

export interface UploadedFileRecord {
  id: string
  name: string
  size: string
  type: 'CSV' | 'Excel'
  uploadedAt: string
  uploadedBy: string
  rows: number
  status: FileProcessingStatus
}

export interface WorkspaceMember {
  id: string
  name: string
  email: string
  role: UserRole
  status: 'Active' | 'Invited'
  lastActive: string
}
