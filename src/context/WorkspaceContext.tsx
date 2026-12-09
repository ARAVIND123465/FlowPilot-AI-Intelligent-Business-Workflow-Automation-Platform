import { useState, type ReactNode } from 'react'
import {
  MOCK_NOTIFICATIONS,
  MOCK_WORKSPACES,
  type ShellNotification,
} from '../data/mockShell'
import { WorkspaceContext } from './workspace-context'

export function WorkspaceProvider({ children }: { children: ReactNode }) {
  const [activeWorkspaceId, setActiveWorkspaceId] = useState(MOCK_WORKSPACES[0].id)
  const [notifications, setNotifications] = useState<ShellNotification[]>(MOCK_NOTIFICATIONS)

  const activeWorkspace =
    MOCK_WORKSPACES.find((w) => w.id === activeWorkspaceId) ?? MOCK_WORKSPACES[0]

  const unreadCount = notifications.filter((n) => !n.read).length

  const markAllNotificationsRead = () => {
    setNotifications((prev) => prev.map((n) => ({ ...n, read: true })))
  }

  const markNotificationRead = (id: string) => {
    setNotifications((prev) =>
      prev.map((n) => (n.id === id ? { ...n, read: true } : n)),
    )
  }

  return (
    <WorkspaceContext.Provider
      value={{
        workspaces: MOCK_WORKSPACES,
        activeWorkspace,
        setActiveWorkspaceId,
        notifications,
        unreadCount,
        markAllNotificationsRead,
        markNotificationRead,
      }}
    >
      {children}
    </WorkspaceContext.Provider>
  )
}
