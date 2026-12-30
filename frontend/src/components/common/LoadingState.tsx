import { Loader2 } from 'lucide-react'

interface LoadingStateProps {
  title?: string
  description?: string
}

export function LoadingState({
  title = 'Analysing project request…',
  description = 'Extracting requirements, verifying evidence quotes, scoring completeness, and building your brief.',
}: LoadingStateProps) {
  return (
    <div
      role="status"
      aria-live="polite"
      className="space-y-4 rounded-xl border border-slate-200 bg-white p-6 shadow-xs"
    >
      <div className="flex items-center gap-3">
        <Loader2 className="h-5 w-5 animate-spin text-blue-600" aria-hidden="true" />
        <div>
          <p className="text-sm font-semibold text-slate-900">{title}</p>
          <p className="text-xs text-slate-500">{description}</p>
        </div>
      </div>

      <div className="grid gap-3 pt-2 sm:grid-cols-2 lg:grid-cols-4">
        {[1, 2, 3, 4].map((index) => (
          <div
            key={index}
            className="h-20 rounded-lg border border-slate-100 bg-slate-50"
          />
        ))}
      </div>

      <div className="space-y-2.5 pt-2">
        <div className="h-4 w-1/3 rounded bg-slate-100" />
        <div className="h-3.5 w-full rounded bg-slate-100" />
        <div className="h-3.5 w-5/6 rounded bg-slate-100" />
      </div>
    </div>
  )
}
