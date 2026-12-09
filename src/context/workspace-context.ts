import { createContext, useContext } from 'react'
import type { WorkspaceOption } from '../types'
import type { ShellNotification } from '../data/mockShell'

export interface WorkspaceContextValue {
  workspaces: WorkspaceOption[]
  activeWorkspace: WorkspaceOption
  setActiveWorkspaceId: (id: string) => void
  notifications: ShellNotification[]
  unreadCount: number
  markAllNotificationsRead: () => void
  markNotificationRead: (id: string) => void
}

export const WorkspaceContext = createContext<WorkspaceContextValue | undefined>(
  undefined,
)

export function useWorkspace() {
  const ctx = useContext(WorkspaceContext)
  if (!ctx) {
    throw new Error('useWorkspace must be used within WorkspaceProvider')
  }
  return ctx
}
