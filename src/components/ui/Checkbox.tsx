import { useId, type InputHTMLAttributes } from 'react'
import { Check } from 'lucide-react'
import { cn } from '../../utils/cn'

export interface CheckboxProps
  extends Omit<InputHTMLAttributes<HTMLInputElement>, 'type'> {
  label: string
  description?: string
}

/**
 * Accessible enterprise checkbox with crisp indigo checked state.
 */
export function Checkbox({
  label,
  description,
  id,
  className,
  checked,
  ...props
}: CheckboxProps) {
  const generatedId = useId()
  const checkboxId = id ?? generatedId

  return (
    <label
      htmlFor={checkboxId}
      className={cn(
        'inline-flex items-start gap-2.5 cursor-pointer select-none group',
        props.disabled && 'cursor-not-allowed opacity-60',
        className,
      )}
    >
      <span className="relative flex h-4 w-4 mt-0.5 shrink-0 items-center justify-center">
        <input
          id={checkboxId}
          type="checkbox"
          checked={checked}
          className="peer sr-only"
          {...props}
        />
        <span
          className={cn(
            'flex h-4 w-4 items-center justify-center rounded border transition-colors duration-150',
            'border-slate-300 bg-white group-hover:border-slate-400',
            'peer-checked:border-brand-600 peer-checked:bg-brand-600',
            'peer-focus-visible:ring-4 peer-focus-visible:ring-brand-500/20',
          )}
        >
          <Check
            className={cn(
              'h-3 w-3 text-white stroke-[2.5] transition-opacity duration-100',
              checked ? 'opacity-100' : 'opacity-0',
            )}
            aria-hidden="true"
          />
        </span>
      </span>

      <span className="flex flex-col">
        <span className="text-sm font-medium text-navy-800 group-hover:text-navy-950">
          {label}
        </span>
        {description && (
          <span className="text-xs text-slate-500">{description}</span>
        )}
      </span>
    </label>
  )
}
