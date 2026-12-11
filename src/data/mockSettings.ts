export interface CompanyProfileData {
  companyName: string
  businessEmail: string
  industry: string
  website: string
  description: string
  logoDataUrl: string | null
  logoFileName: string | null
}

export interface WorkspaceMetadata {
  workspaceName: string
  workspaceId: string
  ownerName: string
  ownerEmail: string
  createdAt: string
}

export type TeamMemberRole = 'Admin' | 'Member'

export interface TeamMemberRecord {
  id: string
  name: string
  email: string
  role: TeamMemberRole
  status: 'Active' | 'Invited'
  isPrimaryOwner?: boolean
}

export interface WorkspacePreferencesData {
  timezone: string
  dateFormat: string
  emailNotifications: boolean
  workflowNotifications: boolean
  failureAlerts: boolean
}

export const INITIAL_COMPANY_PROFILE: CompanyProfileData = {
  companyName: 'Acme Operations Inc.',
  businessEmail: 'ops-admin@acme-ops.com',
  industry: 'Logistics & Supply Chain',
  website: 'https://acme-ops.com',
  description:
    'Automated revenue reconciliation, vendor onboarding, and cross-regional fulfillment workflows powered by FlowPilot AI.',
  logoDataUrl: null,
  logoFileName: null,
}

export const INDUSTRY_OPTIONS = [
  { value: 'Logistics & Supply Chain', label: 'Logistics & Supply Chain' },
  { value: 'Enterprise Software', label: 'Enterprise Software' },
  { value: 'Financial Services', label: 'Financial Services' },
  { value: 'Healthcare Operations', label: 'Healthcare Operations' },
  { value: 'E-Commerce & Retail', label: 'E-Commerce & Retail' },
  { value: 'Manufacturing', label: 'Manufacturing' },
]

export const INITIAL_WORKSPACE_METADATA: WorkspaceMetadata = {
  workspaceName: 'Acme Operations',
  workspaceId: 'ws_acme_9482_prod',
  ownerName: 'Alex Morgan',
  ownerEmail: 'alex.morgan@acme-ops.com',
  createdAt: 'March 14, 2025',
}

export const MOCK_TEAM_MEMBERS: TeamMemberRecord[] = [
  {
    id: 'mem-1',
    name: 'Alex Morgan',
    email: 'alex.morgan@acme-ops.com',
    role: 'Admin',
    status: 'Active',
    isPrimaryOwner: true,
  },
  {
    id: 'mem-2',
    name: 'Priya Nair',
    email: 'priya.nair@acme-ops.com',
    role: 'Admin',
    status: 'Active',
  },
  {
    id: 'mem-3',
    name: 'Daniel Cho',
    email: 'daniel.cho@acme-ops.com',
    role: 'Member',
    status: 'Active',
  },
  {
    id: 'mem-4',
    name: 'Elena Rostova',
    email: 'elena.rostova@acme-ops.com',
    role: 'Member',
    status: 'Active',
  },
  {
    id: 'mem-5',
    name: 'Marcus Vance',
    email: 'marcus.vance@acme-ops.com',
    role: 'Member',
    status: 'Invited',
  },
]

export const TIMEZONE_OPTIONS = [
  { value: 'UTC', label: 'UTC (Coordinated Universal Time)' },
  { value: 'America/New_York', label: 'America/New_York (EST / EDT)' },
  { value: 'America/Los_Angeles', label: 'America/Los_Angeles (PST / PDT)' },
  { value: 'Europe/London', label: 'Europe/London (GMT / BST)' },
  { value: 'Europe/Berlin', label: 'Europe/Berlin (CET / CEST)' },
  { value: 'Asia/Kolkata', label: 'Asia/Kolkata (IST · UTC+5:30)' },
  { value: 'Asia/Singapore', label: 'Asia/Singapore (SGT · UTC+8:00)' },
]

export const DATE_FORMAT_OPTIONS = [
  { value: 'MMM DD, YYYY', label: 'MMM DD, YYYY (Dec 09, 2026)' },
  { value: 'MM/DD/YYYY', label: 'MM/DD/YYYY (12/09/2026)' },
  { value: 'DD/MM/YYYY', label: 'DD/MM/YYYY (09/12/2026)' },
  { value: 'YYYY-MM-DD', label: 'YYYY-MM-DD (2026-12-09)' },
]

export const DEFAULT_PREFERENCES: WorkspacePreferencesData = {
  timezone: 'America/New_York',
  dateFormat: 'MMM DD, YYYY',
  emailNotifications: true,
  workflowNotifications: true,
  failureAlerts: true,
}
