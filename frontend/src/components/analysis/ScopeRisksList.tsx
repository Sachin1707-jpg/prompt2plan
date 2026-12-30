import { ShieldAlert } from 'lucide-react'
import type { RiskSeverity, ScopeRisk } from '../../types/brief'
import { Badge } from '../common/Badge'
import { Card } from '../common/Card'

interface ScopeRisksListProps {
  risks: ScopeRisk[]
}

const severityVariant: Record<RiskSeverity, 'danger' | 'warning' | 'neutral'> = {
  high: 'danger',
  medium: 'warning',
  low: 'neutral',
}

export function ScopeRisksList({ risks }: ScopeRisksListProps) {
  return (
    <Card padding="md" className="space-y-4">
      <div className="flex items-center justify-between gap-2 border-b border-slate-100 pb-3">
        <div className="flex items-center gap-2">
          <ShieldAlert className="h-4 w-4 text-rose-600" aria-hidden="true" />
          <h3 className="text-sm font-semibold text-slate-900">Scope risks</h3>
        </div>
        <Badge variant="danger">{risks.length}</Badge>
      </div>

      {risks.length === 0 ? (
        <p className="text-sm text-slate-500">
          No grounded scope risks identified for this request.
        </p>
      ) : (
      <div className="space-y-3">
        {risks.map((risk) => (
          <div
            key={risk.id}
            className="rounded-lg border border-slate-200 bg-slate-50/50 p-4"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="text-sm font-semibold text-slate-900">{risk.title}</p>
              <div className="flex items-center gap-2">
                <Badge variant="neutral">{risk.category}</Badge>
                <Badge variant={severityVariant[risk.severity]}>
                  {risk.severity.charAt(0).toUpperCase() + risk.severity.slice(1)} risk
                </Badge>
              </div>
            </div>
            <p className="mt-2 text-xs leading-relaxed text-slate-600">
              {risk.description}
            </p>
            <div className="mt-2.5 rounded-md border border-slate-200 bg-white px-3 py-2 text-xs text-slate-700">
              <span className="font-semibold text-slate-900">Mitigation:</span>{' '}
              {risk.mitigation}
            </div>
          </div>
        ))}
      </div>
      )}
    </Card>
  )
}
