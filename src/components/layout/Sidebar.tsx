import { useMemo, useState } from 'react'
import { NavLink, Link, useNavigate } from 'react-router-dom'
import {
  LayoutDashboard,
  Workflow,
  UploadCloud,
  FileSpreadsheet,
  History,
  Blocks,
  Settings,
  Search,
  ChevronDown,
  ChevronRight,
  ChevronsUpDown,
  Check,
  FolderKanban,
  PanelLeftClose,
  PanelLeftOpen,
  X,
  Plus,
} from 'lucide-react'
import { BrandLogo } from '../brand/BrandLogo'
import { useWorkspace } from '../../context/workspace-context'
import { cn } from '../../utils/cn'

interface SidebarProps {
  isCollapsed: boolean
  onToggleCollapse: () => void
  isMobileOpen: boolean
  onCloseMobile: () => void
}

interface NavItem {
  label: string
  to: string
  icon: typeof LayoutDashboard
}

const overviewNavItems: NavItem[] = [
  { label: 'Overview', to: '/dashboard', icon: LayoutDashboard },
  { label: 'Workflows', to: '/workflows', icon: Workflow },
  { label: 'Upload Data', to: '/upload', icon: UploadCloud },
  { label: 'Files', to: '/files', icon: FileSpreadsheet },
  { label: 'Execution History', to: '/executions', icon: History },
]

const toolsNavItems: NavItem[] = [
  { label: 'Integrations', to: '/integrations', icon: Blocks },
  { label: 'Settings', to: '/settings', icon: Settings },
]

const pipelineFolders = [
  { id: 'pl-invoice', name: 'Invoice & Billing', dot: 'bg-amber-400', count: 12 },
  { id: 'pl-recon', name: 'Data Reconciliation', dot: 'bg-emerald-500', count: 8 },
  { id: 'pl-sales', name: 'Sales Ops Sync', dot: 'bg-sky-500', count: 14 },
]

function SidebarNavItem({
  item,
  isCollapsed,
  onNavigate,
}: {
  item: NavItem
  isCollapsed: boolean
  onNavigate: () => void
}) {
  const Icon = item.icon

  return (
    <NavLink
      to={item.to}
      onClick={onNavigate}
      title={isCollapsed ? item.label : undefined}
      className={({ isActive }) =>
        cn(
          'group flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-[13px] font-medium transition-all duration-150',
          isCollapsed && 'justify-center px-2',
          isActive
            ? 'bg-white text-slate-900 shadow-2xs ring-1 ring-slate-200/90'
            : 'text-slate-600 hover:bg-slate-100/80 hover:text-slate-900',
        )
      }
    >
      {({ isActive }) => (
        <>
          <Icon
            className={cn(
              'h-4 w-4 shrink-0 transition-colors',
              isActive
                ? 'text-brand-600'
                : 'text-slate-400 group-hover:text-slate-600',
            )}
            aria-hidden="true"
          />
          {!isCollapsed && <span className="truncate">{item.label}</span>}
        </>
      )}
    </NavLink>
  )
}

/**
 * Clean enterprise SaaS sidebar matching the modern light-rail layout,
 * featuring search, categorized navigation, collapsible pipelines, and pinned workspace switcher.
 */
export function Sidebar({
  isCollapsed,
  onToggleCollapse,
  isMobileOpen,
  onCloseMobile,
}: SidebarProps) {
  const navigate = useNavigate()
  const { workspaces, activeWorkspace, setActiveWorkspaceId } = useWorkspace()

  const [sidebarFilter, setSidebarFilter] = useState('')
  const [expandedFolder, setExpandedFolder] = useState<string | null>(null)
  const [isWorkspaceOpen, setIsWorkspaceOpen] = useState(false)

  const filteredOverview = useMemo(() => {
    const q = sidebarFilter.trim().toLowerCase()
    if (!q) return overviewNavItems
    return overviewNavItems.filter((item) => item.label.toLowerCase().includes(q))
  }, [sidebarFilter])

  const filteredTools = useMemo(() => {
    const q = sidebarFilter.trim().toLowerCase()
    if (!q) return toolsNavItems
    return toolsNavItems.filter((item) => item.label.toLowerCase().includes(q))
  }, [sidebarFilter])

  const sidebarBody = (
    <div className="flex h-full flex-col bg-[#FAFAFC] border-r border-slate-200/80 text-slate-700">
      {/* Brand Header */}
      <div
        className={cn(
          'flex h-14 shrink-0 items-center px-3.5',
          isCollapsed ? 'justify-center' : 'justify-between',
        )}
      >
        <Link
          to="/dashboard"
          onClick={onCloseMobile}
          className="focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 rounded-lg"
        >
          {isCollapsed ? (
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-600 text-white font-semibold text-xs shadow-xs">
              FP
            </div>
          ) : (
            <BrandLogo variant="light" size="sm" />
          )}
        </Link>

        <button
          type="button"
          onClick={onCloseMobile}
          aria-label="Close navigation menu"
          className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-200/60 hover:text-slate-700 lg:hidden cursor-pointer"
        >
          <X className="h-4 w-4" />
        </button>

        {!isCollapsed && (
          <button
            type="button"
            onClick={onToggleCollapse}
            aria-label="Collapse sidebar"
            title="Collapse sidebar"
            className="hidden lg:inline-flex rounded-lg p-1.5 text-slate-400 hover:bg-slate-200/60 hover:text-slate-700 transition-colors cursor-pointer"
          >
            <PanelLeftClose className="h-4 w-4" />
          </button>
        )}
      </div>

      {/* Sidebar Quick Search */}
      {!isCollapsed && (
        <div className="px-3 pb-3">
          <div className="relative">
            <Search
              className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-slate-400"
              aria-hidden="true"
            />
            <input
              type="search"
              value={sidebarFilter}
              onChange={(e) => setSidebarFilter(e.target.value)}
              placeholder="Search..."
              aria-label="Filter navigation"
              className="h-8 w-full rounded-lg border border-slate-200/90 bg-white pl-8 pr-10 text-xs text-slate-900 placeholder:text-slate-400 focus:border-brand-400 focus:outline-none focus:ring-2 focus:ring-brand-500/15"
            />
            <kbd className="pointer-events-none absolute right-2 top-1/2 -translate-y-1/2 rounded border border-slate-200 bg-slate-50 px-1 py-0.5 text-[10px] font-medium text-slate-400">
              ⌘F
            </kbd>
          </div>
        </div>
      )}

      {/* Navigation Sections */}
      <nav className="flex-1 overflow-y-auto px-3 py-1 space-y-5" aria-label="Primary">
        {/* OVERVIEW */}
        <div className="space-y-0.5">
          {!isCollapsed && (
            <p className="px-2.5 pb-1 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
              Overview
            </p>
          )}
          {filteredOverview.map((item) => (
            <SidebarNavItem
              key={item.to}
              item={item}
              isCollapsed={isCollapsed}
              onNavigate={onCloseMobile}
            />
          ))}
        </div>

        {/* PIPELINES */}
        {!isCollapsed && !sidebarFilter && (
          <div className="space-y-1">
            <div className="flex items-center justify-between px-2.5 pb-0.5">
              <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                Pipelines
              </p>
              <button
                type="button"
                onClick={() => {
                  onCloseMobile()
                  navigate('/workflows')
                }}
                aria-label="Create new pipeline"
                title="View all workflows"
                className="rounded p-0.5 text-slate-400 hover:bg-slate-200/70 hover:text-slate-700 cursor-pointer"
              >
                <Plus className="h-3.5 w-3.5" />
              </button>
            </div>

            {pipelineFolders.map((folder) => {
              const isOpen = expandedFolder === folder.id
              return (
                <div key={folder.id}>
                  <button
                    type="button"
                    onClick={() =>
                      setExpandedFolder((prev) =>
                        prev === folder.id ? null : folder.id,
                      )
                    }
                    className="flex w-full items-center justify-between rounded-lg px-2.5 py-1.5 text-[13px] font-medium text-slate-600 hover:bg-slate-100/80 hover:text-slate-900 transition-colors cursor-pointer"
                  >
                    <span className="flex items-center gap-2 min-w-0">
                      <span
                        className={cn('h-2 w-2 rounded-full shrink-0', folder.dot)}
                        aria-hidden="true"
                      />
                      <span className="truncate">{folder.name}</span>
                    </span>
                    {isOpen ? (
                      <ChevronDown className="h-3.5 w-3.5 text-slate-400 shrink-0" />
                    ) : (
                      <ChevronRight className="h-3.5 w-3.5 text-slate-400 shrink-0" />
                    )}
                  </button>
                  {isOpen && (
                    <div className="ml-5 mt-0.5 border-l border-slate-200 pl-2.5 py-1 space-y-1">
                      <button
                        type="button"
                        onClick={() => {
                          onCloseMobile()
                          navigate('/workflows')
                        }}
                        className="flex w-full items-center justify-between rounded px-2 py-1 text-xs text-slate-600 hover:bg-white hover:text-slate-900 cursor-pointer"
                      >
                        <span className="flex items-center gap-1.5">
                          <FolderKanban className="h-3 w-3 text-slate-400" />
                          Workflows
                        </span>
                        <span className="text-[11px] text-slate-400">{folder.count}</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          onCloseMobile()
                          navigate('/executions')
                        }}
                        className="flex w-full items-center rounded px-2 py-1 text-xs text-slate-600 hover:bg-white hover:text-slate-900 cursor-pointer"
                      >
                        Recent runs
                      </button>
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        )}

        {/* TOOLS */}
        <div className="space-y-0.5">
          {!isCollapsed && (
            <p className="px-2.5 pb-1 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
              Tools
            </p>
          )}
          {filteredTools.map((item) => (
            <SidebarNavItem
              key={item.to}
              item={item}
              isCollapsed={isCollapsed}
              onNavigate={onCloseMobile}
            />
          ))}
        </div>

        {!isCollapsed &&
          sidebarFilter.trim() !== '' &&
          filteredOverview.length === 0 &&
          filteredTools.length === 0 && (
            <p className="px-2.5 py-2 text-xs text-slate-400">
              No matching menu items.
            </p>
          )}
      </nav>

      {/* Bottom Workspace Selector Card */}
      <div className="relative shrink-0 border-t border-slate-200/80 p-3 space-y-2">
        {isCollapsed ? (
          <button
            type="button"
            onClick={onToggleCollapse}
            aria-label="Expand sidebar"
            title="Expand sidebar"
            className="hidden lg:flex w-full items-center justify-center rounded-lg p-2 text-slate-500 hover:bg-slate-200/60 hover:text-slate-900 transition-colors cursor-pointer"
          >
            <PanelLeftOpen className="h-4 w-4" />
          </button>
        ) : (
          <div>
            <button
              type="button"
              onClick={() => setIsWorkspaceOpen((prev) => !prev)}
              aria-expanded={isWorkspaceOpen}
              className="flex w-full items-center justify-between gap-2 rounded-xl border border-slate-200/90 bg-white p-2 text-left shadow-2xs hover:border-slate-300 transition-colors cursor-pointer"
            >
              <div className="flex items-center gap-2.5 min-w-0">
                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-navy-900 text-xs font-semibold text-white">
                  {activeWorkspace.name.slice(0, 2).toUpperCase()}
                </div>
                <div className="min-w-0 leading-tight">
                  <p className="truncate text-xs font-semibold text-slate-900">
                    {activeWorkspace.name}
                  </p>
                  <p className="truncate text-[11px] text-slate-500">
                    {activeWorkspace.plan} · {activeWorkspace.region}
                  </p>
                </div>
              </div>
              <ChevronsUpDown className="h-3.5 w-3.5 shrink-0 text-slate-400" />
            </button>

            {isWorkspaceOpen && (
              <div className="absolute bottom-16 left-3 right-3 rounded-xl border border-slate-200 bg-white p-1.5 shadow-lg z-30">
                <p className="px-2 py-1 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                  Switch Workspace
                </p>
                {workspaces.map((ws) => {
                  const selected = ws.id === activeWorkspace.id
                  return (
                    <button
                      key={ws.id}
                      type="button"
                      onClick={() => {
                        setActiveWorkspaceId(ws.id)
                        setIsWorkspaceOpen(false)
                      }}
                      className={cn(
                        'flex w-full items-center justify-between rounded-lg px-2 py-1.5 text-left text-xs transition-colors cursor-pointer',
                        selected
                          ? 'bg-brand-50 text-brand-800 font-medium'
                          : 'text-slate-700 hover:bg-slate-50',
                      )}
                    >
                      <span className="truncate">{ws.name}</span>
                      {selected && <Check className="h-3.5 w-3.5 text-brand-600 shrink-0" />}
                    </button>
                  )
                })}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  )

  return (
    <>
      <aside
        className={cn(
          'hidden lg:block shrink-0 transition-all duration-200',
          isCollapsed ? 'w-[68px]' : 'w-60',
        )}
      >
        <div
          className={cn(
            'fixed inset-y-0 left-0 z-30 transition-all duration-200',
            isCollapsed ? 'w-[68px]' : 'w-60',
          )}
        >
          {sidebarBody}
        </div>
      </aside>

      {isMobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden" role="dialog" aria-modal="true">
          <div
            className="fixed inset-0 bg-navy-950/50 backdrop-blur-[1px]"
            onClick={onCloseMobile}
            aria-hidden="true"
          />
          <div className="relative z-10 w-60 max-w-[80vw] h-full">{sidebarBody}</div>
        </div>
      )}
    </>
  )
}
