import { useState } from 'react'
import { Outlet } from 'react-router-dom'
import { Sidebar } from '../components/layout/Sidebar'
import { TopNav } from '../components/layout/TopNav'
import { WorkspaceProvider } from '../context/WorkspaceContext'

/**
 * Main authenticated enterprise SaaS shell pairing the crisp light sidebar,
 * sticky white top bar, and white/neutral main workspace.
 */
export function AppLayout() {
  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false)
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false)

  return (
    <WorkspaceProvider>
      <div className="min-h-screen flex bg-[#F7F8FA] text-slate-900">
        <Sidebar
          isCollapsed={isSidebarCollapsed}
          onToggleCollapse={() => setIsSidebarCollapsed((prev) => !prev)}
          isMobileOpen={isMobileMenuOpen}
          onCloseMobile={() => setIsMobileMenuOpen(false)}
        />

        <div className="flex flex-1 flex-col min-w-0 bg-white lg:bg-[#F7F8FA]">
          <TopNav onOpenMobileMenu={() => setIsMobileMenuOpen(true)} />

          <main className="flex-1 px-4 py-5 sm:px-6">
            <div className="mx-auto max-w-[1440px]">
              <Outlet />
            </div>
          </main>
        </div>
      </div>
    </WorkspaceProvider>
  )
}
