import type { ReactNode } from 'react'
import { AlertCircle, CheckCircle2, Info, AlertTriangle, X } from 'lucide-react'
import { cn } from '../../utils/cn'

export type AlertVariant = 'info' | 'success' | 'warning' | 'error'

interface AlertProps {
  variant?: AlertVariant
  title?: string
  children: ReactNode
  onDismiss?: () => void
  className?: string
}

const variantStyles: Record<
  AlertVariant,
  { container: string; iconColor: string; Icon: typeof Info }
> = {
  info: {
    container: 'border-blue-200 bg-blue-50/80 text-blue-900',
    iconColor: 'text-blue-600',
    Icon: Info,
  },
  success: {
    container: 'border-emerald-200 bg-emerald-50/80 text-emerald-900',
    iconColor: 'text-emerald-600',
    Icon: CheckCircle2,
  },
  warning: {
    container: 'border-amber-200 bg-amber-50/80 text-amber-900',
    iconColor: 'text-amber-600',
    Icon: AlertTriangle,
  },
  error: {
    container: 'border-rose-200 bg-rose-50/80 text-rose-900',
    iconColor: 'text-rose-600',
    Icon: AlertCircle,
  },
}

export function Alert({
  variant = 'info',
  title,
  children,
  onDismiss,
  className,
}: AlertProps) {
  const { container, iconColor, Icon } = variantStyles[variant]

  return (
    <div
      role={variant === 'error' ? 'alert' : 'status'}
      className={cn(
        'flex items-start gap-3 rounded-lg border px-3.5 py-3 text-sm',
        container,
        className,
      )}
    >
      <Icon className={cn('h-4 w-4 mt-0.5 shrink-0', iconColor)} aria-hidden="true" />
      <div className="flex-1 min-w-0">
        {title && <p className="font-semibold leading-5">{title}</p>}
        <div className={cn('text-xs leading-5', title ? 'mt-0.5 opacity-90' : 'text-sm')}>
          {children}
        </div>
      </div>
      {onDismiss && (
        <button
          type="button"
          onClick={onDismiss}
          aria-label="Dismiss notification"
          className="rounded p-0.5 opacity-60 hover:opacity-100 transition-opacity cursor-pointer"
        >
          <X className="h-4 w-4" />
        </button>
      )}
    </div>
  )
}
