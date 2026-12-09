import { Plug, Unplug, ArrowUpRight } from 'lucide-react'
import type { IntegrationItem } from '../../data/mockIntegrations'
import { Card, CardContent, CardFooter } from '../ui/Card'
import { Badge } from '../ui/Badge'
import { Button } from '../ui/Button'
import { IntegrationLogo } from './IntegrationLogo'

interface IntegrationCardProps {
  integration: IntegrationItem
  onConnect: (item: IntegrationItem) => void
  onDisconnect: (item: IntegrationItem) => void
  onViewDetails: (item: IntegrationItem) => void
}

/**
 * Reusable marketplace integration card with status badge, category,
 * Connect/Disconnect action, and View Details trigger.
 */
export function IntegrationCard({
  integration,
  onConnect,
  onDisconnect,
  onViewDetails,
}: IntegrationCardProps) {
  return (
    <Card className="flex flex-col justify-between rounded-2xl border-slate-200/90 shadow-2xs transition-all duration-150 hover:border-slate-300 hover:shadow-xs">
      <CardContent className="p-5 space-y-4">
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <IntegrationLogo iconKey={integration.iconKey} />
            <div className="min-w-0">
              <h3 className="truncate text-base font-semibold text-navy-900">
                {integration.name}
              </h3>
              <span className="mt-0.5 inline-block text-[11px] font-medium text-slate-500">
                {integration.category}
              </span>
            </div>
          </div>

          <Badge
            variant={integration.connected ? 'success' : 'neutral'}
            dot
            className="shrink-0"
          >
            {integration.connected ? 'Connected' : 'Not connected'}
          </Badge>
        </div>

        <p className="text-xs sm:text-sm leading-relaxed text-slate-600">
          {integration.description}
        </p>

        {integration.connected && integration.connectedAccount && (
          <div className="rounded-lg border border-emerald-200/70 bg-emerald-50/50 px-3 py-1.5 text-[11px] text-emerald-800 truncate">
            Active target: <span className="font-medium">{integration.connectedAccount}</span>
          </div>
        )}
      </CardContent>

      <CardFooter className="gap-2 bg-slate-50/60 px-5 py-3 rounded-b-2xl">
        {integration.connected ? (
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => onDisconnect(integration)}
            leftIcon={<Unplug className="h-3.5 w-3.5 text-rose-600" />}
            className="text-rose-700 hover:bg-rose-50 hover:border-rose-200"
          >
            Disconnect
          </Button>
        ) : (
          <Button
            type="button"
            variant="primary"
            size="sm"
            onClick={() => onConnect(integration)}
            leftIcon={<Plug className="h-3.5 w-3.5" />}
          >
            Connect
          </Button>
        )}

        <Button
          type="button"
          variant="ghost"
          size="sm"
          onClick={() => onViewDetails(integration)}
          rightIcon={<ArrowUpRight className="h-3.5 w-3.5" />}
        >
          View Details
        </Button>
      </CardFooter>
    </Card>
  )
}
