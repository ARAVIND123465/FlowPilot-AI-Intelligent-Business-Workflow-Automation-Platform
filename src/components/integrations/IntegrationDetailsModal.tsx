import { CheckCircle2, ShieldCheck, Sparkles, Plug, Unplug } from 'lucide-react'
import type { IntegrationItem } from '../../data/mockIntegrations'
import { Modal } from '../ui/Modal'
import { Badge } from '../ui/Badge'
import { Button } from '../ui/Button'
import { Alert } from '../ui/Alert'
import { IntegrationLogo } from './IntegrationLogo'

interface IntegrationDetailsModalProps {
  integration: IntegrationItem | null
  onClose: () => void
  onConnect: (item: IntegrationItem) => void
  onDisconnect: (item: IntegrationItem) => void
}

/**
 * Modal displaying integration overview, features, use cases,
 * informational permissions, and Connect / Disconnect actions.
 */
export function IntegrationDetailsModal({
  integration,
  onClose,
  onConnect,
  onDisconnect,
}: IntegrationDetailsModalProps) {
  if (!integration) return null

  return (
    <Modal
      isOpen={Boolean(integration)}
      onClose={onClose}
      title={integration.name}
      description={`${integration.category} Integration`}
      size="lg"
      footer={
        <>
          <Button variant="outline" onClick={onClose}>
            Close
          </Button>
          {integration.connected ? (
            <Button
              variant="danger"
              onClick={() => {
                onClose()
                onDisconnect(integration)
              }}
              leftIcon={<Unplug className="h-4 w-4" />}
            >
              Disconnect
            </Button>
          ) : (
            <Button
              onClick={() => {
                onClose()
                onConnect(integration)
              }}
              leftIcon={<Plug className="h-4 w-4" />}
            >
              Connect {integration.name}
            </Button>
          )}
        </>
      }
    >
      <div className="space-y-5">
        {/* Top Summary */}
        <div className="flex flex-col gap-3 rounded-xl border border-slate-200/80 bg-slate-50/70 p-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-3.5">
            <IntegrationLogo iconKey={integration.iconKey} size="lg" />
            <div>
              <div className="flex items-center gap-2 flex-wrap">
                <h3 className="text-base font-semibold text-navy-900">
                  {integration.name}
                </h3>
                <Badge
                  variant={integration.connected ? 'success' : 'neutral'}
                  dot
                >
                  {integration.connected ? 'Connected (Demo)' : 'Not connected'}
                </Badge>
              </div>
              <p className="mt-1 text-xs sm:text-sm text-slate-600">
                {integration.description}
              </p>
            </div>
          </div>
        </div>

        {/* Main Features & Use Cases */}
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div className="rounded-xl border border-slate-200/90 p-4">
            <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Main Features
            </h4>
            <ul className="mt-3 space-y-2">
              {integration.features.map((feat) => (
                <li
                  key={feat}
                  className="flex items-start gap-2 text-xs text-slate-700 leading-relaxed"
                >
                  <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600 shrink-0 mt-0.5" />
                  <span>{feat}</span>
                </li>
              ))}
            </ul>
          </div>

          <div className="rounded-xl border border-slate-200/90 p-4">
            <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Example Use Cases
            </h4>
            <ul className="mt-3 space-y-2.5">
              {integration.useCases.map((useCase) => (
                <li
                  key={useCase}
                  className="flex items-start gap-2 text-xs text-slate-700 leading-relaxed"
                >
                  <Sparkles className="h-3.5 w-3.5 text-brand-600 shrink-0 mt-0.5" />
                  <span>{useCase}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>

        {/* Required Permissions (Informational Only) */}
        <div className="rounded-xl border border-slate-200/90 p-4">
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-brand-600" aria-hidden="true" />
            <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Required Permissions (Informational Only)
            </h4>
          </div>
          <ul className="mt-2.5 space-y-1.5">
            {integration.permissions.map((perm) => (
              <li key={perm} className="text-xs text-slate-600 pl-6 list-disc">
                {perm}
              </li>
            ))}
          </ul>
        </div>

        <Alert variant="info" title="Frontend demo connection">
          Connecting {integration.name} in this UI preview simulates workspace
          authorization without performing live Google/Slack OAuth or calling
          external APIs.
        </Alert>
      </div>
    </Modal>
  )
}
