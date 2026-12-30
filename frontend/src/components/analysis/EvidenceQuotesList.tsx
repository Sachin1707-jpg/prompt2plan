import { Quote } from 'lucide-react'
import type { EvidenceQuote } from '../../types/brief'
import { Badge } from '../common/Badge'
import { Card } from '../common/Card'

interface EvidenceQuotesListProps {
  quotes: EvidenceQuote[]
}

export function EvidenceQuotesList({ quotes }: EvidenceQuotesListProps) {
  return (
    <Card padding="md" className="space-y-4">
      <div className="flex items-center justify-between gap-2 border-b border-slate-100 pb-3">
        <div className="flex items-center gap-2">
          <Quote className="h-4 w-4 text-blue-600" aria-hidden="true" />
          <h3 className="text-sm font-semibold text-slate-900">
            Evidence quotes
          </h3>
        </div>
        <Badge variant="blue">{quotes.length}</Badge>
      </div>

      {quotes.length === 0 ? (
        <p className="text-sm text-slate-500">
          No verbatim evidence quotes available for this analysis.
        </p>
      ) : (
      <div className="grid gap-3 md:grid-cols-2">
        {quotes.map((entry) => (
          <blockquote
            key={entry.id}
            className="rounded-lg border border-slate-200 border-l-4 border-l-blue-600 bg-slate-50/40 p-3.5"
          >
            <p className="text-xs leading-relaxed text-slate-800 italic">
              &ldquo;{entry.quote}&rdquo;
            </p>
            <footer className="mt-2 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-500">
              <span className="font-medium text-slate-600">
                {entry.relatedTo}
              </span>
              <span>{entry.sourceLabel}</span>
            </footer>
          </blockquote>
        ))}
      </div>
      )}
    </Card>
  )
}
