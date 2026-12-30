import {
  AlertTriangle,
  CheckCircle2,
  CircleHelp,
  FileText,
  ListChecks,
  Mail,
  ShieldAlert,
} from 'lucide-react'
import type { EmailDraft } from '../../services/emailApi'
import type { AnalysisResult } from '../../types/brief'
import { Badge } from '../common/Badge'
import { Button } from '../common/Button'
import { Card } from '../common/Card'
import { SummaryStatCard } from '../dashboard/SummaryStatCard'
import { EvidenceQuotesList } from './EvidenceQuotesList'
import { MissingDecisionsList } from './MissingDecisionsList'
import { RequirementsPanel } from './RequirementsPanel'
import { ScopeRisksList } from './ScopeRisksList'
import { VagueTermsList } from './VagueTermsList'

interface AnalysisDashboardProps {
  analysis: AnalysisResult
  emailDrafts?: EmailDraft[]
  onOpenEmailComposer: () => void
  onOpenQuestions: () => void
}

export function AnalysisDashboard({
  analysis,
  emailDrafts = [],
  onOpenEmailComposer,
  onOpenQuestions,
}: AnalysisDashboardProps) {
  const latestDraft = emailDrafts[0] ?? null
  const readinessVariant =
    analysis.summary.readinessLabel === 'Ready to scope'
      ? 'success'
      : analysis.summary.readinessLabel === 'Partially defined'
        ? 'warning'
        : 'danger'

  const completenessVariant =
    analysis.completeness.level === 'high'
      ? 'success'
      : analysis.completeness.level === 'medium'
        ? 'warning'
        : 'danger'

  const breakdownEntries = Object.entries(analysis.completeness.breakdown)

  return (
    <div className="space-y-6">
      {/* Summary Header */}
      <Card padding="lg" className="space-y-4">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
          <div className="min-w-0 flex-1 space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="blue">{analysis.summary.projectType}</Badge>
              <Badge variant={readinessVariant}>
                {analysis.summary.readinessLabel}
              </Badge>
              <Badge variant={completenessVariant}>
                Completeness: {analysis.completeness.score}/100
              </Badge>
            </div>
            <h2 className="text-xl font-semibold tracking-tight text-slate-900">
              {analysis.summary.projectTitle}
            </h2>
            <p className="max-w-3xl text-sm leading-relaxed text-slate-600">
              {analysis.summary.summary}
            </p>
          </div>

          <div className="flex shrink-0 flex-wrap items-center gap-2.5">
            <Button variant="secondary" onClick={onOpenQuestions}>
              Client questions
            </Button>
            <Button variant="secondary" onClick={onOpenEmailComposer}>
              <Mail className="h-4 w-4" aria-hidden="true" />
              Email Client
              {latestDraft && (
                <Badge
                  variant={
                    latestDraft.status === 'sent'
                      ? 'success'
                      : latestDraft.status === 'failed'
                        ? 'danger'
                        : 'warning'
                  }
                  className="ml-1"
                >
                  {latestDraft.status}
                </Badge>
              )}
            </Button>
          </div>
        </div>

        {/* Deterministic completeness breakdown */}
        {breakdownEntries.length > 0 && (
          <div className="space-y-2.5 border-t border-slate-100 pt-4">
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
              <span className="font-semibold text-slate-700">
                Completeness breakdown
              </span>
              <span className="text-slate-500">
                {analysis.completeness.notes}
              </span>
            </div>
            <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
              {breakdownEntries.map(([category, ratio]) => {
                const percent = Math.round(ratio * 100)
                return (
                  <div
                    key={category}
                    className="rounded-lg border border-slate-200 bg-slate-50/70 px-3 py-2"
                  >
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-medium capitalize text-slate-700">
                        {category.replace(/_/g, ' ')}
                      </span>
                      <span className="font-semibold tabular-nums text-slate-900">
                        {percent}%
                      </span>
                    </div>
                    <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-slate-200">
                      <div
                        className="h-full rounded-full bg-blue-600"
                        style={{ width: `${percent}%` }}
                      />
                    </div>
                  </div>
                )
              })}
            </div>
          </div>
        )}
      </Card>

      {/* Stat Cards */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <SummaryStatCard
          label="Confirmed requirements"
          value={analysis.completeness.confirmedCount}
          helperText="Verified verbatim in request"
          tone="success"
          icon={<CheckCircle2 className="h-4 w-4" aria-hidden="true" />}
        />
        <SummaryStatCard
          label="Unclear requirements"
          value={analysis.completeness.unclearCount}
          helperText="Needs detail or conflict resolution"
          tone="warning"
          icon={<AlertTriangle className="h-4 w-4" aria-hidden="true" />}
        />
        <SummaryStatCard
          label="Missing decisions"
          value={analysis.completeness.missingCount}
          helperText="Not specified in request"
          tone="danger"
          icon={<CircleHelp className="h-4 w-4" aria-hidden="true" />}
        />
        <SummaryStatCard
          label="Scope risks"
          value={analysis.scopeRisks.length}
          helperText={`${analysis.scopeRisks.filter((r) => r.severity === 'high').length} high severity`}
          tone="blue"
          icon={<ShieldAlert className="h-4 w-4" aria-hidden="true" />}
        />
      </div>

      {/* Original Project Request */}
      <Card padding="md" className="space-y-3">
        <div className="flex items-center gap-2 border-b border-slate-100 pb-2.5">
          <FileText className="h-4 w-4 text-slate-600" aria-hidden="true" />
          <h3 className="text-sm font-semibold text-slate-900">
            Original project request
          </h3>
        </div>
        <p className="whitespace-pre-wrap rounded-lg border border-slate-100 bg-slate-50/70 p-3.5 text-sm leading-relaxed text-slate-700">
          {analysis.sourceRequest}
        </p>
      </Card>

      {/* Confirmed vs Unclear Requirements */}
      <RequirementsPanel
        confirmed={analysis.confirmedRequirements}
        unclear={analysis.unclearRequirements}
      />

      {/* Deliverables */}
      <Card padding="md" className="space-y-3">
        <div className="flex items-center justify-between gap-2 border-b border-slate-100 pb-3">
          <div className="flex items-center gap-2">
            <ListChecks className="h-4 w-4 text-blue-600" aria-hidden="true" />
            <h3 className="text-sm font-semibold text-slate-900">
              Deliverables
            </h3>
          </div>
          <Badge variant="blue">{analysis.deliverables.length}</Badge>
        </div>

        {analysis.deliverables.length === 0 ? (
          <p className="text-sm text-slate-500">
            No explicit deliverables were extracted. You can add them in the Project brief editor.
          </p>
        ) : (
          <ul className="grid gap-2 sm:grid-cols-2">
            {analysis.deliverables.map((item, index) => (
              <li
                key={`del-${index}`}
                className="flex items-start gap-2 rounded-lg border border-slate-100 bg-slate-50/70 px-3 py-2.5 text-sm text-slate-800"
              >
                <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-blue-600" aria-hidden="true" />
                <span>{item}</span>
              </li>
            ))}
          </ul>
        )}
      </Card>

      <MissingDecisionsList decisions={analysis.missingDecisions} />

      <VagueTermsList terms={analysis.vagueTerms} />

      <ScopeRisksList risks={analysis.scopeRisks} />

      <EvidenceQuotesList quotes={analysis.evidenceQuotes} />
    </div>
  )
}
