import { useState } from 'react'
import { Building2, Layers, Users, SlidersHorizontal } from 'lucide-react'
import { PageHeader } from '../../components/layout/PageHeader'
import { Badge } from '../../components/ui/Badge'
import { GeneralSettingsTab } from '../../components/settings/GeneralSettingsTab'
import { WorkspaceDetailsTab } from '../../components/settings/WorkspaceDetailsTab'
import { TeamMembersTab } from '../../components/settings/TeamMembersTab'
import { PreferencesTab } from '../../components/settings/PreferencesTab'
import { SystemConnectionStatus } from '../../components/system/SystemConnectionStatus'
import { useWorkspace } from '../../context/workspace-context'
import { cn } from '../../utils/cn'

type SettingsTabId = 'general' | 'workspace' | 'team' | 'preferences'

const SETTINGS_TABS: Array<{
  id: SettingsTabId
  label: string
  description: string
  icon: typeof Building2
}> = [
  {
    id: 'general',
    label: 'General',
    description: 'Company profile & branding',
    icon: Building2,
  },
  {
    id: 'workspace',
    label: 'Workspace',
    description: 'Tenant ID, owner & name',
    icon: Layers,
  },
  {
    id: 'team',
    label: 'Team Members',
    description: 'Roles & invitations',
    icon: Users,
  },
  {
    id: 'preferences',
    label: 'Preferences',
    description: 'Time zone & alerts',
    icon: SlidersHorizontal,
  },
]

export function WorkspaceSettingsPage() {
  const { activeWorkspace } = useWorkspace()
  const [activeTab, setActiveTab] = useState<SettingsTabId>('general')

  return (
    <div className="space-y-6">
      <PageHeader
        title="Workspace Settings"
        description="Manage your company profile, workspace details, team permissions, and preferences."
        actions={
          <Badge variant="brand" dot>
            {activeWorkspace.name} · {activeWorkspace.plan}
          </Badge>
        }
      />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Secondary Settings Navigation */}
        <aside className="lg:col-span-3">
          <nav
            aria-label="Settings sections"
            className="flex gap-2 overflow-x-auto pb-1 lg:flex-col lg:overflow-visible lg:pb-0"
          >
            {SETTINGS_TABS.map((tab) => {
              const Icon = tab.icon
              const isActive = tab.id === activeTab
              return (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setActiveTab(tab.id)}
                  aria-current={isActive ? 'page' : undefined}
                  className={cn(
                    'flex shrink-0 items-center gap-3 rounded-xl border px-3.5 py-2.5 text-left transition-all duration-150 cursor-pointer',
                    isActive
                      ? 'border-brand-200 bg-white text-navy-900 shadow-2xs ring-1 ring-brand-500/15'
                      : 'border-transparent bg-transparent text-slate-600 hover:bg-white/70 hover:text-navy-900',
                  )}
                >
                  <div
                    className={cn(
                      'flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border',
                      isActive
                        ? 'border-brand-200 bg-brand-50 text-brand-600'
                        : 'border-slate-200/80 bg-white text-slate-400',
                    )}
                  >
                    <Icon className="h-4 w-4" aria-hidden="true" />
                  </div>
                  <div className="min-w-0">
                    <p className="text-xs sm:text-sm font-semibold truncate">
                      {tab.label}
                    </p>
                    <p className="hidden lg:block text-[11px] text-slate-400 truncate">
                      {tab.description}
                    </p>
                  </div>
                </button>
              )
            })}
          </nav>
        </aside>

        {/* Active Settings Panel */}
        <section className="lg:col-span-9 min-w-0">
          {activeTab === 'general' && <GeneralSettingsTab />}
          {activeTab === 'workspace' && (
            <div className="space-y-5">
              <WorkspaceDetailsTab key={activeWorkspace.id} />
              <SystemConnectionStatus />
            </div>
          )}
          {activeTab === 'team' && <TeamMembersTab />}
          {activeTab === 'preferences' && <PreferencesTab />}
        </section>
      </div>
    </div>
  )
}
