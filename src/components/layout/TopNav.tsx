import { useEffect, useMemo, useRef, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import {
  Menu,
  Search,
  Bell,
  ChevronDown,
  Check,
  Building2,
  Settings,
  LogOut,
  Sparkles,
  CheckCheck,
  ArrowRight,
  AlertTriangle,
  TrendingUp,
} from 'lucide-react'
import { useWorkspace } from '../../context/workspace-context'
import { QUICK_SEARCH_ITEMS } from '../../data/mockShell'
import { Modal } from '../ui/Modal'
import { Button } from '../ui/Button'
import { cn } from '../../utils/cn'

interface TopNavProps {
  onOpenMobileMenu: () => void
}

type OpenMenu = 'workspace' | 'notifications' | 'profile' | 'search' | null

const ROUTE_BREADCRUMBS: Record<string, { section: string; page: string }> = {
  '/dashboard': { section: 'Overview', page: 'Home' },
  '/workflows': { section: 'Overview', page: 'Workflows' },
  '/upload': { section: 'Overview', page: 'Upload Data' },
  '/files': { section: 'Overview', page: 'Files' },
  '/executions': { section: 'Overview', page: 'Execution History' },
  '/integrations': { section: 'Tools', page: 'Integrations' },
  '/settings': { section: 'Tools', page: 'Workspace Settings' },
}

/**
 * Crisp white top navigation bar matching the reference enterprise dashboard:
 * breadcrumb path, workspace switcher, global search, notifications, Get AI Insight action, and user profile.
 */
export function TopNav({ onOpenMobileMenu }: TopNavProps) {
  const navigate = useNavigate()
  const location = useLocation()
  const {
    workspaces,
    activeWorkspace,
    setActiveWorkspaceId,
    notifications,
    unreadCount,
    markAllNotificationsRead,
    markNotificationRead,
  } = useWorkspace()

  const [openMenu, setOpenMenu] = useState<OpenMenu>(null)
  const [searchQuery, setSearchQuery] = useState('')
  const [isInsightOpen, setIsInsightOpen] = useState(false)

  const containerRef = useRef<HTMLDivElement>(null)
  const searchInputRef = useRef<HTMLInputElement>(null)

  const crumb = ROUTE_BREADCRUMBS[location.pathname] ?? {
    section: 'Overview',
    page: 'Workspace',
  }

  const filteredSearchItems = useMemo(() => {
    const q = searchQuery.trim().toLowerCase()
    if (!q) return QUICK_SEARCH_ITEMS.slice(0, 6)
    return QUICK_SEARCH_ITEMS.filter(
      (item) =>
        item.label.toLowerCase().includes(q) ||
        item.category.toLowerCase().includes(q),
    )
  }, [searchQuery])

  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (
        containerRef.current &&
        !containerRef.current.contains(event.target as Node)
      ) {
        setOpenMenu(null)
      }
    }

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setOpenMenu(null)
        searchInputRef.current?.blur()
      }
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault()
        setOpenMenu('search')
        window.setTimeout(() => searchInputRef.current?.focus(), 0)
      }
    }

    document.addEventListener('mousedown', handleClickOutside)
    window.addEventListener('keydown', handleKeyDown)
    return () => {
      document.removeEventListener('mousedown', handleClickOutside)
      window.removeEventListener('keydown', handleKeyDown)
    }
  }, [])

  const toggleMenu = (menu: Exclude<OpenMenu, null>) => {
    setOpenMenu((prev) => (prev === menu ? null : menu))
  }

  const handleNavigateFromSearch = (href: string) => {
    setOpenMenu(null)
    setSearchQuery('')
    navigate(href)
  }

  return (
    <>
      <header
        ref={containerRef}
        className="sticky top-0 z-20 flex h-14 shrink-0 items-center justify-between gap-3 border-b border-slate-200/80 bg-white px-4 sm:px-6"
      >
        {/* Left: Mobile Menu + Breadcrumb + Compact Workspace Selector */}
        <div className="flex items-center gap-3 min-w-0">
          <button
            type="button"
            onClick={onOpenMobileMenu}
            aria-label="Open navigation menu"
            className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-600 hover:bg-slate-50 hover:text-slate-900 lg:hidden cursor-pointer"
          >
            <Menu className="h-4 w-4" />
          </button>

          <nav aria-label="Breadcrumb" className="hidden sm:flex items-center gap-1.5 text-sm">
            <span className="text-slate-400">{crumb.section}</span>
            <span className="text-slate-300">/</span>
            <span className="font-medium text-slate-900">{crumb.page}</span>
          </nav>

          {/* Top Workspace Selector */}
          <div className="relative">
            <button
              type="button"
              onClick={() => toggleMenu('workspace')}
              aria-expanded={openMenu === 'workspace'}
              className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50/80 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100 transition-colors cursor-pointer"
            >
              <Building2 className="h-3.5 w-3.5 text-brand-600" aria-hidden="true" />
              <span className="max-w-[120px] truncate">{activeWorkspace.name}</span>
              <ChevronDown className="h-3 w-3 text-slate-400" aria-hidden="true" />
            </button>

            {openMenu === 'workspace' && (
              <div className="absolute left-0 mt-2 w-60 rounded-xl border border-slate-200 bg-white p-1.5 shadow-lg z-30">
                <p className="px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                  Active Workspace
                </p>
                {workspaces.map((ws) => {
                  const selected = ws.id === activeWorkspace.id
                  return (
                    <button
                      key={ws.id}
                      type="button"
                      onClick={() => {
                        setActiveWorkspaceId(ws.id)
                        setOpenMenu(null)
                      }}
                      className={cn(
                        'flex w-full items-center justify-between rounded-lg px-2.5 py-2 text-left text-xs transition-colors cursor-pointer',
                        selected
                          ? 'bg-brand-50 text-brand-900 font-medium'
                          : 'text-slate-700 hover:bg-slate-50',
                      )}
                    >
                      <div className="min-w-0">
                        <p className="truncate">{ws.name}</p>
                        <p className="text-[11px] text-slate-400">
                          {ws.plan} · {ws.region}
                        </p>
                      </div>
                      {selected && (
                        <Check className="h-3.5 w-3.5 text-brand-600 shrink-0" />
                      )}
                    </button>
                  )
                })}
              </div>
            )}
          </div>
        </div>

        {/* Right: Quick Search, Notifications, Get AI Insight, User Profile */}
        <div className="flex items-center gap-2">
          {/* Search Trigger / Popover */}
          <div className="relative">
            <button
              type="button"
              onClick={() => {
                toggleMenu('search')
                window.setTimeout(() => searchInputRef.current?.focus(), 20)
              }}
              aria-label="Search workspace"
              className="inline-flex h-8 items-center gap-2 rounded-lg border border-slate-200 bg-slate-50/70 px-2.5 text-xs text-slate-500 hover:bg-slate-100 hover:text-slate-800 transition-colors cursor-pointer"
            >
              <Search className="h-3.5 w-3.5" />
              <span className="hidden md:inline">Search</span>
              <kbd className="hidden md:inline rounded border border-slate-200 bg-white px-1 py-0.2 text-[10px] text-slate-400">
                ⌘K
              </kbd>
            </button>

            {openMenu === 'search' && (
              <div className="absolute right-0 mt-2 w-72 sm:w-80 rounded-xl border border-slate-200 bg-white p-2 shadow-lg z-30">
                <div className="relative mb-1.5">
                  <Search className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-slate-400" />
                  <input
                    ref={searchInputRef}
                    type="search"
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' && filteredSearchItems.length > 0) {
                        e.preventDefault()
                        handleNavigateFromSearch(filteredSearchItems[0].href)
                      }
                    }}
                    placeholder="Jump to page or workflow..."
                    className="h-8 w-full rounded-lg border border-slate-200 bg-slate-50 pl-8 pr-3 text-xs text-slate-900 focus:border-brand-500 focus:bg-white focus:outline-none"
                  />
                </div>
                <div className="max-h-56 overflow-y-auto space-y-0.5">
                  {filteredSearchItems.length === 0 ? (
                    <p className="py-4 text-center text-xs text-slate-400">
                      No matching items found.
                    </p>
                  ) : (
                    filteredSearchItems.map((item) => (
                      <button
                        key={item.id}
                        type="button"
                        onClick={() => handleNavigateFromSearch(item.href)}
                        className="flex w-full items-center justify-between rounded-lg px-2.5 py-1.5 text-left text-xs text-slate-700 hover:bg-slate-50 hover:text-slate-900 cursor-pointer"
                      >
                        <span className="truncate font-medium">{item.label}</span>
                        <span className="ml-2 rounded bg-slate-100 px-1.5 py-0.5 text-[10px] text-slate-500">
                          {item.category}
                        </span>
                      </button>
                    ))
                  )}
                </div>
              </div>
            )}
          </div>

          {/* Notifications */}
          <div className="relative">
            <button
              type="button"
              onClick={() => toggleMenu('notifications')}
              aria-label="Notifications"
              aria-expanded={openMenu === 'notifications'}
              className={cn(
                'relative inline-flex h-8 w-8 items-center justify-center rounded-lg border transition-colors cursor-pointer',
                openMenu === 'notifications'
                  ? 'border-brand-300 bg-brand-50 text-brand-700'
                  : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-50 hover:text-slate-900',
              )}
            >
              <Bell className="h-4 w-4" />
              {unreadCount > 0 && (
                <span
                  className="absolute right-1.5 top-1.5 h-2 w-2 rounded-full bg-rose-500 ring-2 ring-white"
                  aria-hidden="true"
                />
              )}
            </button>

            {openMenu === 'notifications' && (
              <div className="absolute right-0 mt-2 w-80 sm:w-96 rounded-xl border border-slate-200 bg-white shadow-lg z-30">
                <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-semibold text-slate-900">
                      Notifications
                    </span>
                    {unreadCount > 0 && (
                      <span className="rounded-full bg-brand-50 px-2 py-0.5 text-[11px] font-semibold text-brand-700">
                        {unreadCount} new
                      </span>
                    )}
                  </div>
                  {unreadCount > 0 && (
                    <button
                      type="button"
                      onClick={markAllNotificationsRead}
                      className="inline-flex items-center gap-1 text-xs font-medium text-brand-600 hover:text-brand-700 cursor-pointer"
                    >
                      <CheckCheck className="h-3.5 w-3.5" />
                      Mark all read
                    </button>
                  )}
                </div>

                <div className="divide-y divide-slate-100 max-h-72 overflow-y-auto">
                  {notifications.map((notif) => (
                    <button
                      key={notif.id}
                      type="button"
                      onClick={() => {
                        markNotificationRead(notif.id)
                        setOpenMenu(null)
                        navigate(notif.href)
                      }}
                      className={cn(
                        'flex w-full items-start gap-3 px-4 py-3 text-left transition-colors hover:bg-slate-50 cursor-pointer',
                        !notif.read && 'bg-brand-50/30',
                      )}
                    >
                      <span
                        className={cn(
                          'mt-1.5 h-2 w-2 shrink-0 rounded-full',
                          notif.severity === 'error'
                            ? 'bg-rose-500'
                            : notif.severity === 'success'
                              ? 'bg-emerald-500'
                              : 'bg-brand-500',
                        )}
                      />
                      <div className="min-w-0 flex-1">
                        <p className="text-xs font-semibold text-slate-900">
                          {notif.title}
                        </p>
                        <p className="mt-0.5 text-xs text-slate-600 leading-relaxed">
                          {notif.detail}
                        </p>
                        <p className="mt-1 text-[11px] text-slate-400">{notif.time}</p>
                      </div>
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* Get AI Insight Pill Button */}
          <button
            type="button"
            onClick={() => setIsInsightOpen(true)}
            className="hidden sm:inline-flex h-8 items-center gap-1.5 rounded-full border border-brand-200 bg-brand-50/70 px-3 text-xs font-medium text-brand-700 hover:bg-brand-100/80 transition-colors cursor-pointer"
          >
            <span>Get AI Insight</span>
            <Sparkles className="h-3.5 w-3.5 text-brand-600" aria-hidden="true" />
          </button>

          {/* User Avatar Profile Dropdown */}
          <div className="relative">
            <button
              type="button"
              onClick={() => toggleMenu('profile')}
              aria-expanded={openMenu === 'profile'}
              className="flex items-center gap-1.5 rounded-full border border-slate-200 bg-white p-0.5 pr-2 hover:bg-slate-50 transition-colors cursor-pointer"
            >
              <div className="flex h-7 w-7 items-center justify-center rounded-full bg-navy-900 text-[11px] font-semibold text-white">
                AM
              </div>
              <ChevronDown className="h-3.5 w-3.5 text-slate-400" aria-hidden="true" />
            </button>

            {openMenu === 'profile' && (
              <div className="absolute right-0 mt-2 w-56 rounded-xl border border-slate-200 bg-white p-1.5 shadow-lg z-30">
                <div className="border-b border-slate-100 px-3 py-2">
                  <p className="text-xs font-semibold text-slate-900">Alex Morgan</p>
                  <p className="truncate text-xs text-slate-500">
                    alex.morgan@acme-ops.com
                  </p>
                </div>
                <div className="py-1 space-y-0.5">
                  <button
                    type="button"
                    onClick={() => {
                      setOpenMenu(null)
                      navigate('/settings')
                    }}
                    className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 cursor-pointer"
                  >
                    <Settings className="h-3.5 w-3.5 text-slate-400" />
                    Workspace Settings
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setOpenMenu(null)
                      navigate('/login')
                    }}
                    className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-xs font-medium text-rose-600 hover:bg-rose-50 cursor-pointer"
                  >
                    <LogOut className="h-3.5 w-3.5" />
                    Sign out
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      </header>

      {/* AI Workspace Insight Modal */}
      <Modal
        isOpen={isInsightOpen}
        onClose={() => setIsInsightOpen(false)}
        title="FlowPilot AI Operational Summary"
        description={`Snapshot insights for ${activeWorkspace.name} (${activeWorkspace.region}).`}
        size="md"
        footer={
          <>
            <Button variant="outline" onClick={() => setIsInsightOpen(false)}>
              Close
            </Button>
            <Button
              onClick={() => {
                setIsInsightOpen(false)
                navigate('/executions')
              }}
              rightIcon={<ArrowRight className="h-4 w-4" />}
            >
              Inspect Executions
            </Button>
          </>
        }
      >
        <div className="space-y-3">
          <div className="flex items-start gap-3 rounded-xl border border-emerald-200 bg-emerald-50/70 p-3.5">
            <TrendingUp className="h-4 w-4 text-emerald-600 mt-0.5 shrink-0" />
            <div>
              <p className="text-xs font-semibold text-emerald-900">
                Execution throughput is up 14.2% this week
              </p>
              <p className="mt-0.5 text-xs text-emerald-800/80">
                Invoice Reconciliation and CRM Lead Enrichment accounted for 68% of
                all successful runs.
              </p>
            </div>
          </div>
          <div className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50/70 p-3.5">
            <AlertTriangle className="h-4 w-4 text-amber-600 mt-0.5 shrink-0" />
            <div>
              <p className="text-xs font-semibold text-amber-900">
                28 failed runs concentrated in SAP Vendor Sync
              </p>
              <p className="mt-0.5 text-xs text-amber-800/80">
                Schema validation flagged missing tax IDs in recent CSV uploads.
                Review the latest batch in Execution History.
              </p>
            </div>
          </div>
        </div>
      </Modal>
    </>
  )
}
