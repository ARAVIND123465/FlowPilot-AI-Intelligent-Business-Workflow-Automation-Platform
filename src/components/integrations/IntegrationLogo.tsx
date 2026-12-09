import {
  FileSpreadsheet,
  Mail,
  MessageSquare,
  HardDrive,
  BookOpen,
} from 'lucide-react'
import type { IntegrationIconKey } from '../../data/mockIntegrations'
import { cn } from '../../utils/cn'

interface IntegrationLogoProps {
  iconKey: IntegrationIconKey
  size?: 'md' | 'lg'
}

const iconConfig: Record<
  IntegrationIconKey,
  {
    bg: string
    color: string
    Icon: typeof FileSpreadsheet
  }
> = {
  'google-sheets': {
    bg: 'bg-emerald-50 border-emerald-200/80',
    color: 'text-emerald-600',
    Icon: FileSpreadsheet,
  },
  gmail: {
    bg: 'bg-rose-50 border-rose-200/80',
    color: 'text-rose-600',
    Icon: Mail,
  },
  slack: {
    bg: 'bg-brand-50 border-brand-200/80',
    color: 'text-brand-600',
    Icon: MessageSquare,
  },
  'google-drive': {
    bg: 'bg-sky-50 border-sky-200/80',
    color: 'text-sky-600',
    Icon: HardDrive,
  },
  notion: {
    bg: 'bg-slate-100 border-slate-200/90',
    color: 'text-navy-900',
    Icon: BookOpen,
  },
}

/**
 * Clean enterprise application icon badge for marketplace cards and modals.
 */
export function IntegrationLogo({
  iconKey,
  size = 'md',
}: IntegrationLogoProps) {
  const cfg = iconConfig[iconKey]
  const Icon = cfg.Icon

  return (
    <div
      className={cn(
        'flex shrink-0 items-center justify-center rounded-xl border shadow-2xs',
        cfg.bg,
        cfg.color,
        size === 'lg' ? 'h-12 w-12' : 'h-10 w-10',
      )}
      aria-hidden="true"
    >
      <Icon className={size === 'lg' ? 'h-6 w-6' : 'h-5 w-5'} />
    </div>
  )
}
