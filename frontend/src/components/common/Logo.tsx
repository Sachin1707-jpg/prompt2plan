import { FileCheck2 } from 'lucide-react'
import { cn } from '../../utils/cn'

interface LogoProps {
  onClick?: () => void
  className?: string
  showWordmark?: boolean
}

export function Logo({ onClick, className, showWordmark = true }: LogoProps) {
  const content = (
    <span className={cn('inline-flex items-center gap-2.5', className)}>
      <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-blue-600 text-white shadow-xs">
        <FileCheck2 className="h-4 w-4" aria-hidden="true" />
      </span>
      {showWordmark && (
        <span className="text-[15px] font-semibold tracking-tight text-slate-900">
          Prompt2Plan
        </span>
      )}
    </span>
  )

  if (onClick) {
    return (
      <button
        type="button"
        onClick={onClick}
        className="inline-flex cursor-pointer items-center rounded-lg focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-600 focus-visible:ring-offset-2"
        aria-label="Go to Prompt2Plan home"
      >
        {content}
      </button>
    )
  }

  return content
}
