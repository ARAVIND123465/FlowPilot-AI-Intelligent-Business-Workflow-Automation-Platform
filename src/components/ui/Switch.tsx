import { useId } from 'react'
import { cn } from '../../utils/cn'

interface SwitchProps {
  label: string
  description?: string
  checked: boolean
  onChange: (checked: boolean) => void
  disabled?: boolean
  id?: string
}

/**
 * Accessible enterprise toggle switch for boolean preferences.
 */
export function Switch({
  label,
  description,
  checked,
  onChange,
  disabled = false,
  id,
}: SwitchProps) {
  const generatedId = useId()
  const switchId = id ?? generatedId

  return (
    <div className="flex items-start justify-between gap-4 py-3">
      <label
        htmlFor={switchId}
        className={cn(
          'flex-1 cursor-pointer select-none',
          disabled && 'cursor-not-allowed opacity-60',
        )}
      >
        <span className="block text-sm font-medium text-navy-900">{label}</span>
        {description && (
          <span className="mt-0.5 block text-xs leading-relaxed text-slate-500">
            {description}
          </span>
        )}
      </label>

      <button
        id={switchId}
        type="button"
        role="switch"
        aria-checked={checked}
        disabled={disabled}
        onClick={() => onChange(!checked)}
        className={cn(
          'relative inline-flex h-6 w-11 shrink-0 items-center rounded-full border-2 border-transparent transition-colors duration-150 cursor-pointer',
          'focus:outline-none focus-visible:ring-4 focus-visible:ring-brand-500/25',
          'disabled:cursor-not-allowed disabled:opacity-55',
          checked ? 'bg-brand-600' : 'bg-slate-300',
        )}
      >
        <span
          className={cn(
            'pointer-events-none inline-block h-5 w-5 transform rounded-full bg-white shadow-xs transition-transform duration-150',
            checked ? 'translate-x-5' : 'translate-x-0',
          )}
        />
      </button>
    </div>
  )
}
