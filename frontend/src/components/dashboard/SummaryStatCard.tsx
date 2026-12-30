import type { ReactNode } from 'react'
import { cn } from '../../utils/cn'

interface SummaryStatCardProps {
  label: string
  value: number
  helperText?: string
  icon: ReactNode
  tone?: 'neutral' | 'success' | 'warning' | 'danger' | 'blue'
}

const toneClasses = {
  neutral: 'bg-slate-50 text-slate-600 border-slate-200',
  blue: 'bg-blue-50 text-blue-600 border-blue-200',
  success: 'bg-emerald-50 text-emerald-600 border-emerald-200',
  warning: 'bg-amber-50 text-amber-600 border-amber-200',
  danger: 'bg-rose-50 text-rose-600 border-rose-200',
}

export function SummaryStatCard({
  label,
  value,
  helperText,
  icon,
  tone = 'neutral',
}: SummaryStatCardProps) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-medium text-slate-500">{label}</p>
          <p className="mt-1.5 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">
            {value}
          </p>
        </div>
        <div
          className={cn(
            'flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border',
            toneClasses[tone],
          )}
        >
          {icon}
        </div>
      </div>
      {helperText && (
        <p className="mt-2 text-xs text-slate-500">{helperText}</p>
      )}
    </div>
  )
}
