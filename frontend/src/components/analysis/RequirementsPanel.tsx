import { AlertTriangle, CheckCircle2, Quote } from 'lucide-react'
import type { RequirementItem } from '../../types/brief'
import { Badge } from '../common/Badge'
import { Card } from '../common/Card'

interface RequirementsPanelProps {
  confirmed: RequirementItem[]
  unclear: RequirementItem[]
}

export function RequirementsPanel({
  confirmed,
  unclear,
}: RequirementsPanelProps) {
  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <Card padding="md" className="space-y-4">
        <div className="flex items-center justify-between gap-2 border-b border-slate-100 pb-3">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 text-emerald-600" aria-hidden="true" />
            <h3 className="text-sm font-semibold text-slate-900">
              Confirmed requirements
            </h3>
          </div>
          <Badge variant="success">{confirmed.length}</Badge>
        </div>

        {confirmed.length === 0 ? (
          <p className="text-sm text-slate-500">
            No confirmed requirements verified in this request.
          </p>
        ) : (
          <ul className="space-y-3">
            {confirmed.map((item) => (
              <li
                key={item.id}
                className="rounded-lg border border-slate-100 bg-slate-50/70 p-3.5"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="text-sm font-medium text-slate-900">{item.title}</p>
                  {item.category && <Badge variant="neutral">{item.category}</Badge>}
                </div>
                <p className="mt-1 text-xs leading-relaxed text-slate-600">
                  {item.detail}
                </p>
                {item.evidenceQuote && (
                  <div className="mt-2.5 flex items-start gap-1.5 border-l-2 border-emerald-300 pl-2.5 text-xs text-slate-500 italic">
                    <Quote className="mt-0.5 h-3 w-3 shrink-0 text-emerald-600" aria-hidden="true" />
                    <span>&ldquo;{item.evidenceQuote}&rdquo;</span>
                  </div>
                )}
              </li>
            ))}
          </ul>
        )}
      </Card>

      <Card padding="md" className="space-y-4">
        <div className="flex items-center justify-between gap-2 border-b border-slate-100 pb-3">
          <div className="flex items-center gap-2">
            <AlertTriangle className="h-4 w-4 text-amber-600" aria-hidden="true" />
            <h3 className="text-sm font-semibold text-slate-900">
              Unclear requirements
            </h3>
          </div>
          <Badge variant="warning">{unclear.length}</Badge>
        </div>

        {unclear.length === 0 ? (
          <p className="text-sm text-slate-500">
            No unclear requirements flagged.
          </p>
        ) : (
          <ul className="space-y-3">
            {unclear.map((item) => (
              <li
                key={item.id}
                className="rounded-lg border border-amber-100 bg-amber-50/40 p-3.5"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="text-sm font-medium text-slate-900">{item.title}</p>
                  {item.category && <Badge variant="neutral">{item.category}</Badge>}
                </div>
                <p className="mt-1 text-xs leading-relaxed text-slate-600">
                  {item.detail}
                </p>
                {item.evidenceQuote && (
                  <div className="mt-2.5 flex items-start gap-1.5 border-l-2 border-amber-300 pl-2.5 text-xs text-slate-500 italic">
                    <Quote className="mt-0.5 h-3 w-3 shrink-0 text-amber-600" aria-hidden="true" />
                    <span>&ldquo;{item.evidenceQuote}&rdquo;</span>
                  </div>
                )}
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  )
}
