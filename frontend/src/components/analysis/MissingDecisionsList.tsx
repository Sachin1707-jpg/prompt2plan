import { CircleHelp } from 'lucide-react'
import type { MissingDecision, Priority } from '../../types/brief'
import { Badge } from '../common/Badge'
import { Card } from '../common/Card'

interface MissingDecisionsListProps {
  decisions: MissingDecision[]
}

const impactVariant: Record<Priority, 'danger' | 'warning' | 'neutral'> = {
  high: 'danger',
  medium: 'warning',
  low: 'neutral',
}

export function MissingDecisionsList({ decisions }: MissingDecisionsListProps) {
  return (
    <Card padding="md" className="space-y-4">
      <div className="flex items-center justify-between gap-2 border-b border-slate-100 pb-3">
        <div className="flex items-center gap-2">
          <CircleHelp className="h-4 w-4 text-rose-600" aria-hidden="true" />
          <h3 className="text-sm font-semibold text-slate-900">
            Missing decisions
          </h3>
        </div>
        <Badge variant="danger">{decisions.length}</Badge>
      </div>

      <div className="divide-y divide-slate-100">
        {decisions.length === 0 ? (
          <p className="py-2 text-sm text-slate-500">
            No missing decisions flagged.
          </p>
        ) : (
          decisions.map((decision) => (
          <div
            key={decision.id}
            className="flex flex-col gap-2 py-3.5 first:pt-1 last:pb-1 sm:flex-row sm:items-start sm:justify-between"
          >
            <div className="min-w-0">
              <p className="text-sm font-medium text-slate-900">
                {decision.topic}
              </p>
              <p className="mt-1 text-xs leading-relaxed text-slate-600">
                {decision.reason}
              </p>
            </div>
            <div className="flex shrink-0 items-center gap-2">
              <Badge variant="neutral">{decision.owner}</Badge>
              <Badge variant={impactVariant[decision.impact]}>
                {decision.impact.charAt(0).toUpperCase() + decision.impact.slice(1)} impact
              </Badge>
            </div>
          </div>
          ))
        )}
      </div>
    </Card>
  )
}
