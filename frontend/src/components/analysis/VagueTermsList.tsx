import { MessageSquareWarning } from 'lucide-react'
import type { VagueTerm } from '../../types/brief'
import { Badge } from '../common/Badge'
import { Card } from '../common/Card'

interface VagueTermsListProps {
  terms: VagueTerm[]
}

export function VagueTermsList({ terms }: VagueTermsListProps) {
  return (
    <Card padding="md" className="space-y-4">
      <div className="flex items-center justify-between gap-2 border-b border-slate-100 pb-3">
        <div className="flex items-center gap-2">
          <MessageSquareWarning className="h-4 w-4 text-amber-600" aria-hidden="true" />
          <h3 className="text-sm font-semibold text-slate-900">Vague terms</h3>
        </div>
        <Badge variant="warning">{terms.length}</Badge>
      </div>

      {terms.length === 0 ? (
        <p className="text-sm text-slate-500">
          No vague terms detected in this request.
        </p>
      ) : (
      <div className="grid gap-3 md:grid-cols-2">
        {terms.map((item) => (
          <div
            key={item.id}
            className="flex flex-col rounded-lg border border-slate-200 bg-white p-3.5"
          >
            <div className="flex items-center gap-2">
              <span className="rounded bg-amber-100 px-2 py-0.5 text-xs font-semibold text-amber-900">
                &ldquo;{item.term}&rdquo;
              </span>
            </div>
            <p className="mt-2 text-xs text-slate-500 italic">
              {item.excerpt}
            </p>
            <p className="mt-2 text-xs leading-relaxed text-slate-700">
              <span className="font-medium text-slate-900">Risk:</span>{' '}
              {item.issue}
            </p>
            <p className="mt-1.5 text-xs leading-relaxed text-blue-700">
              <span className="font-medium">Clarify:</span>{' '}
              {item.clarificationPrompt}
            </p>
          </div>
        ))}
      </div>
      )}
    </Card>
  )
}
