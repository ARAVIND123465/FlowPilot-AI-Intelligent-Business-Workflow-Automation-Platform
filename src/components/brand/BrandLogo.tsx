import { cn } from '../../utils/cn'

interface BrandLogoProps {
  variant?: 'dark' | 'light'
  size?: 'sm' | 'md' | 'lg'
  showTagline?: boolean
  showBadge?: boolean
  className?: string
}

/**
 * FlowPilot AI brand mark and wordmark designed for both light and dark surfaces.
 */
export function BrandLogo({
  variant = 'light',
  size = 'md',
  showTagline = false,
  showBadge = false,
  className,
}: BrandLogoProps) {
  const isDark = variant === 'dark'

  const iconSizes = {
    sm: 'h-7 w-7 rounded-lg',
    md: 'h-8 w-8 rounded-lg',
    lg: 'h-10 w-10 rounded-xl',
  }

  const textSizes = {
    sm: 'text-[15px]',
    md: 'text-lg',
    lg: 'text-xl',
  }

  return (
    <div className={cn('inline-flex items-center gap-2.5', className)}>
      <div
        className={cn(
          'flex shrink-0 items-center justify-center bg-brand-600 text-white shadow-xs ring-1',
          isDark ? 'ring-white/15' : 'ring-brand-700/15',
          iconSizes[size],
        )}
        aria-hidden="true"
      >
        <svg
          viewBox="0 0 24 24"
          fill="none"
          className="h-4.5 w-4.5"
          stroke="currentColor"
          strokeWidth="2.1"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <rect x="3" y="3" width="6" height="6" rx="1.5" />
          <rect x="15" y="3" width="6" height="6" rx="1.5" />
          <rect x="9" y="15" width="6" height="6" rx="1.5" />
          <path d="M9 6h6" />
          <path d="M6 9v2.5A2.5 2.5 0 0 0 8.5 14H12v1" />
          <path d="M18 9v2.5a2.5 2.5 0 0 1-2.5 2.5H12" />
        </svg>
      </div>
      <div className="flex flex-col leading-none">
        <div className="flex items-center gap-1.5">
          <span
            className={cn(
              'font-semibold tracking-tight whitespace-nowrap',
              textSizes[size],
              isDark ? 'text-white' : 'text-navy-900',
            )}
          >
            FlowPilot AI
          </span>
          {showBadge && (
            <span
              className={cn(
                'rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider',
                isDark
                  ? 'bg-brand-500/20 text-brand-200 ring-1 ring-brand-400/25'
                  : 'bg-brand-50 text-brand-700 ring-1 ring-brand-200',
              )}
            >
              Platform
            </span>
          )}
        </div>
        {showTagline && (
          <span
            className={cn(
              'mt-1 text-xs font-normal',
              isDark ? 'text-slate-400' : 'text-slate-500',
            )}
          >
            Intelligent Business Workflow Automation Platform.
          </span>
        )}
      </div>
    </div>
  )
}
