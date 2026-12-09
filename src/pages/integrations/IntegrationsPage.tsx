import { useMemo, useState } from 'react'
import { Search, Plug, CheckCircle2, AlertTriangle } from 'lucide-react'
import { PageHeader } from '../../components/layout/PageHeader'
import { Badge } from '../../components/ui/Badge'
import { Button } from '../../components/ui/Button'
import { Alert } from '../../components/ui/Alert'
import { Modal } from '../../components/ui/Modal'
import { EmptyState } from '../../components/ui/EmptyState'
import { IntegrationCard } from '../../components/integrations/IntegrationCard'
import { IntegrationDetailsModal } from '../../components/integrations/IntegrationDetailsModal'
import { IntegrationLogo } from '../../components/integrations/IntegrationLogo'
import {
  INTEGRATION_CATEGORIES,
  MOCK_INTEGRATIONS,
  type IntegrationFilterCategory,
  type IntegrationItem,
} from '../../data/mockIntegrations'
import { filterIntegrations } from '../../utils/integrationFilters'
import { cn } from '../../utils/cn'

export function IntegrationsPage() {
  const [integrations, setIntegrations] =
    useState<IntegrationItem[]>(MOCK_INTEGRATIONS)
  const [searchQuery, setSearchQuery] = useState('')
  const [selectedCategory, setSelectedCategory] =
    useState<IntegrationFilterCategory>('All')

  // Modals & action feedback state
  const [detailsTarget, setDetailsTarget] = useState<IntegrationItem | null>(null)
  const [connectTarget, setConnectTarget] = useState<IntegrationItem | null>(null)
  const [disconnectTarget, setDisconnectTarget] =
    useState<IntegrationItem | null>(null)
  const [isConnecting, setIsConnecting] = useState(false)
  const [banner, setBanner] = useState<{
    variant: 'success' | 'info'
    title: string
    message: string
  } | null>(null)

  const connectedCount = useMemo(
    () => integrations.filter((item) => item.connected).length,
    [integrations],
  )

  const filteredIntegrations = useMemo(
    () => filterIntegrations(integrations, searchQuery, selectedCategory),
    [integrations, searchQuery, selectedCategory],
  )

  const handleConfirmConnect = () => {
    if (!connectTarget) return
    const target = connectTarget
    setIsConnecting(true)

    window.setTimeout(() => {
      setIsConnecting(false)
      setIntegrations((prev) =>
        prev.map((item) =>
          item.id === target.id
            ? {
                ...item,
                connected: true,
                connectedAccount:
                  item.connectedAccount ?? 'workspace-demo@acme-ops.com (Demo)',
              }
            : item,
        ),
      )
      setConnectTarget(null)
      setBanner({
        variant: 'success',
        title: `${target.name} connected (Demo)`,
        message: `${target.name} is now marked as Connected in this workspace preview. No real OAuth connection was created.`,
      })
    }, 450)
  }

  const handleConfirmDisconnect = () => {
    if (!disconnectTarget) return
    const target = disconnectTarget

    setIntegrations((prev) =>
      prev.map((item) =>
        item.id === target.id
          ? { ...item, connected: false, connectedAccount: undefined }
          : item,
      ),
    )
    setDisconnectTarget(null)
    setBanner({
      variant: 'info',
      title: `${target.name} disconnected`,
      message: `${target.name} has been disconnected from your demo workspace.`,
    })
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Integrations"
        description="Connect your favorite business applications and bring your workflows together."
        actions={
          <div className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-medium text-navy-900 shadow-2xs">
            <Plug className="h-3.5 w-3.5 text-brand-600" aria-hidden="true" />
            <span>
              <strong>{connectedCount}</strong> of {integrations.length} connected
            </span>
            <Badge variant="brand">Demo Mode</Badge>
          </div>
        }
      />

      {banner && (
        <Alert
          variant={banner.variant}
          title={banner.title}
          onDismiss={() => setBanner(null)}
        >
          {banner.message}
        </Alert>
      )}

      {/* Search & Category Filter Controls */}
      <div className="flex flex-col gap-3 rounded-2xl border border-slate-200/90 bg-white p-4 shadow-2xs lg:flex-row lg:items-center lg:justify-between">
        {/* Search integrations */}
        <div className="relative w-full lg:max-w-xs">
          <Search
            className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400"
            aria-hidden="true"
          />
          <input
            type="search"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search integrations..."
            aria-label="Search integrations"
            className="h-9 w-full rounded-lg border border-slate-200 bg-slate-50/70 pl-9 pr-3 text-xs sm:text-sm text-slate-900 placeholder:text-slate-400 focus:border-brand-500 focus:bg-white focus:outline-none focus:ring-4 focus:ring-brand-500/15"
          />
        </div>

        {/* Browse Categories */}
        <div
          role="tablist"
          aria-label="Browse integration categories"
          className="flex flex-wrap items-center gap-1.5"
        >
          {INTEGRATION_CATEGORIES.map((category) => {
            const active = category === selectedCategory
            const count =
              category === 'All'
                ? integrations.length
                : integrations.filter((i) => i.category === category).length
            return (
              <button
                key={category}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => setSelectedCategory(category)}
                className={cn(
                  'inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition-colors cursor-pointer',
                  active
                    ? 'bg-brand-600 text-white shadow-2xs'
                    : 'bg-slate-100/80 text-slate-600 hover:bg-slate-200/70 hover:text-navy-900',
                )}
              >
                <span>{category}</span>
                <span
                  className={cn(
                    'rounded-full px-1.5 py-0.2 text-[10px] tabular-nums',
                    active
                      ? 'bg-white/20 text-white'
                      : 'bg-white text-slate-500',
                  )}
                >
                  {count}
                </span>
              </button>
            )
          })}
        </div>
      </div>

      {/* Integration Marketplace Grid */}
      {filteredIntegrations.length === 0 ? (
        <EmptyState
          title="No integrations match your filter"
          description="Try clearing your search term or selecting the All category to view all available apps."
          action={
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                setSearchQuery('')
                setSelectedCategory('All')
              }}
            >
              Reset filters
            </Button>
          }
        />
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
          {filteredIntegrations.map((integration) => (
            <IntegrationCard
              key={integration.id}
              integration={integration}
              onConnect={setConnectTarget}
              onDisconnect={setDisconnectTarget}
              onViewDetails={setDetailsTarget}
            />
          ))}
        </div>
      )}

      {/* Integration Details Modal */}
      <IntegrationDetailsModal
        integration={detailsTarget}
        onClose={() => setDetailsTarget(null)}
        onConnect={setConnectTarget}
        onDisconnect={setDisconnectTarget}
      />

      {/* Simulated Connect Confirmation Modal */}
      <Modal
        isOpen={Boolean(connectTarget)}
        onClose={() => {
          if (!isConnecting) setConnectTarget(null)
        }}
        title={connectTarget ? `Connect ${connectTarget.name}` : 'Connect App'}
        description="Simulated workspace integration setup (frontend demo only)."
        size="sm"
        footer={
          <>
            <Button
              variant="outline"
              onClick={() => setConnectTarget(null)}
              disabled={isConnecting}
            >
              Cancel
            </Button>
            <Button
              onClick={handleConfirmConnect}
              isLoading={isConnecting}
              loadingText="Connecting..."
              leftIcon={<CheckCircle2 className="h-4 w-4" />}
            >
              Confirm Demo Connection
            </Button>
          </>
        }
      >
        {connectTarget && (
          <div className="space-y-4">
            <div className="flex items-center gap-3 rounded-xl border border-slate-200 bg-slate-50/70 p-3.5">
              <IntegrationLogo iconKey={connectTarget.iconKey} />
              <div>
                <p className="text-sm font-semibold text-navy-900">
                  {connectTarget.name}
                </p>
                <p className="text-xs text-slate-500">
                  {connectTarget.category} · Target: Acme Operations
                </p>
              </div>
            </div>

            <Alert variant="info" title="Demo Connection Notice">
              This is a simulated frontend connection, not a live OAuth flow or
              external API integration.
            </Alert>
          </div>
        )}
      </Modal>

      {/* Disconnect Confirmation Modal */}
      <Modal
        isOpen={Boolean(disconnectTarget)}
        onClose={() => setDisconnectTarget(null)}
        title={
          disconnectTarget
            ? `Disconnect ${disconnectTarget.name}`
            : 'Disconnect Integration'
        }
        description="Pause simulated data sync and notifications for this app."
        size="sm"
        footer={
          <>
            <Button
              variant="outline"
              onClick={() => setDisconnectTarget(null)}
            >
              Cancel
            </Button>
            <Button variant="danger" onClick={handleConfirmDisconnect}>
              Confirm Disconnect
            </Button>
          </>
        }
      >
        {disconnectTarget && (
          <div className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50/70 p-4 text-xs text-amber-900">
            <AlertTriangle className="h-5 w-5 text-amber-600 shrink-0 mt-0.5" />
            <div>
              <p className="font-semibold">
                Disconnect {disconnectTarget.name} from this workspace?
              </p>
              <p className="mt-1 leading-relaxed text-amber-800/90">
                Workflows referencing this demo integration will show as Not
                connected until re-enabled.
              </p>
            </div>
          </div>
        )}
      </Modal>
    </div>
  )
}
