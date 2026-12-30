import { useCallback, useEffect, useState, type FormEvent } from 'react'
import {
  AlertCircle,
  CheckCircle2,
  Download,
  FileText,
  History,
  Loader2,
  Plus,
  RefreshCw,
  Save,
  ShieldAlert,
} from 'lucide-react'
import {
  addReportChecklistItem,
  downloadProjectReportPdf,
  generateProjectReport,
  getLatestProjectReport,
  getReportById,
  listReportVersions,
  saveClarificationAnswer,
  updateProjectDecision,
  updateReportChecklistItem,
  type ChecklistTaskStatus,
  type ClarificationStatus,
  type ProjectReportResponse,
  type ProjectReportVersionSummary,
  type ReportClarificationItem,
  type ReportDecisionItem,
} from '../../services/reportApi'
import { Badge } from '../common/Badge'
import { Button } from '../common/Button'
import { Card } from '../common/Card'
import { EmptyState } from '../common/EmptyState'

interface FinalReportPanelProps {
  conversationId?: string
}

function statusBadgeVariant(status: string) {
  const s = status.toLowerCase()
  if (s === 'confirmed' || s === 'completed' || s === 'answered') return 'success'
  if (
    s === 'unclear' ||
    s === 'in_progress' ||
    s === 'needs_more_info' ||
    s === 'pending_approval' ||
    s === 'medium'
  ) {
    return 'warning'
  }
  if (s === 'missing' || s === 'blocked' || s === 'high') return 'danger'
  return 'neutral'
}

export function FinalReportPanel({ conversationId }: FinalReportPanelProps) {
  const [reportResp, setReportResp] = useState<ProjectReportResponse | null>(null)
  const [versions, setVersions] = useState<ProjectReportVersionSummary[]>([])
  const [isLoading, setIsLoading] = useState(false)
  const [isGenerating, setIsGenerating] = useState(false)
  const [isDownloadingPdf, setIsDownloadingPdf] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [success, setSuccess] = useState<string | null>(null)

  const [newTaskTitle, setNewTaskTitle] = useState('')
  const [newTaskPhase, setNewTaskPhase] = useState('Requirement Finalization')
  const [isAddingTask, setIsAddingTask] = useState(false)

  const [editingAnswerId, setEditingAnswerId] = useState<string | null>(null)
  const [draftAnswer, setDraftAnswer] = useState('')
  const [draftAnswerStatus, setDraftAnswerStatus] =
    useState<ClarificationStatus>('answered')
  const [busyId, setBusyId] = useState<string | null>(null)
  const [expandedHistoryId, setExpandedHistoryId] = useState<string | null>(null)

  const loadLatestAndVersions = useCallback(async (convId: string) => {
    setIsLoading(true)
    setError(null)
    try {
      const [latest, vers] = await Promise.all([
        getLatestProjectReport(convId),
        listReportVersions(convId),
      ])
      setReportResp(latest)
      setVersions(vers)
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Unable to load project report.',
      )
    } finally {
      setIsLoading(false)
    }
  }, [])

  useEffect(() => {
    if (!conversationId) {
      setReportResp(null)
      setVersions([])
      return
    }
    void loadLatestAndVersions(conversationId)
  }, [conversationId, loadLatestAndVersions])

  const handleGenerate = async () => {
    if (!conversationId) return
    setIsGenerating(true)
    setError(null)
    setSuccess(null)
    try {
      const created = await generateProjectReport(conversationId)
      setReportResp(created)
      const vers = await listReportVersions(conversationId)
      setVersions(vers)
      setSuccess(
        `Generated Project Report Version ${created.version}. Previous versions are preserved in the version selector.`,
      )
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Failed to generate final project report.',
      )
    } finally {
      setIsGenerating(false)
    }
  }

  const handleSelectVersion = async (reportId: string) => {
    setIsLoading(true)
    setError(null)
    try {
      const loaded = await getReportById(reportId)
      setReportResp(loaded)
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Unable to load report version.',
      )
    } finally {
      setIsLoading(false)
    }
  }

  const handleDownloadPdf = async () => {
    if (!reportResp) return
    setIsDownloadingPdf(true)
    setError(null)
    setSuccess(null)
    try {
      await downloadProjectReportPdf(
        reportResp.id,
        reportResp.title,
        reportResp.version,
      )
      setSuccess(`Downloaded PDF for ${reportResp.title} (v${reportResp.version}).`)
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Failed to download PDF report.',
      )
    } finally {
      setIsDownloadingPdf(false)
    }
  }

  const refreshActiveReport = async () => {
    if (!reportResp) return
    const updated = await getReportById(reportResp.id)
    setReportResp(updated)
  }

  const handleChecklistStatusChange = async (
    itemId: string,
    status: ChecklistTaskStatus,
  ) => {
    setBusyId(itemId)
    setError(null)
    try {
      await updateReportChecklistItem(itemId, { status })
      await refreshActiveReport()
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Failed to update checklist task.',
      )
    } finally {
      setBusyId(null)
    }
  }

  const handleAddChecklistTask = async (e: FormEvent) => {
    e.preventDefault()
    if (!conversationId || !newTaskTitle.trim()) return
    setIsAddingTask(true)
    setError(null)
    try {
      await addReportChecklistItem(conversationId, {
        title: newTaskTitle.trim(),
        phase: newTaskPhase,
      })
      setNewTaskTitle('')
      await refreshActiveReport()
      setSuccess('Task added to the persistent checklist.')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to add task.')
    } finally {
      setIsAddingTask(false)
    }
  }

  const startEditAnswer = (item: ReportClarificationItem) => {
    setEditingAnswerId(item.id)
    setDraftAnswer(item.answer_text ?? '')
    setDraftAnswerStatus(
      item.status === 'unanswered' ? 'answered' : item.status,
    )
  }

  const handleSaveAnswer = async (item: ReportClarificationItem) => {
    setBusyId(item.id)
    setError(null)
    try {
      await saveClarificationAnswer(item.id, {
        answer_text: draftAnswer,
        status: draftAnswer.trim() ? draftAnswerStatus : 'unanswered',
      })
      setEditingAnswerId(null)
      await refreshActiveReport()
      setSuccess('Clarification answer saved to PostgreSQL.')
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Failed to save clarification answer.',
      )
    } finally {
      setBusyId(null)
    }
  }

  const handleToggleDecision = async (dec: ReportDecisionItem) => {
    if (!dec.id) return
    setBusyId(dec.id)
    setError(null)
    try {
      await updateProjectDecision(dec.id, {
        status: dec.status === 'confirmed' ? 'unresolved' : 'confirmed',
      })
      await refreshActiveReport()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update decision.')
    } finally {
      setBusyId(null)
    }
  }

  if (!conversationId) {
    return (
      <EmptyState
        title="No saved project conversation selected"
        description="Analyse a client request first so Prompt2Plan can save the conversation and generate a versioned Final Project Report."
        icon={<FileText className="h-5 w-5" aria-hidden="true" />}
      />
    )
  }

  if (isLoading && !reportResp) {
    return (
      <Card padding="lg" className="flex items-center gap-3 text-sm text-slate-600">
        <Loader2 className="h-4 w-4 animate-spin text-blue-600" aria-hidden="true" />
        Loading project report…
      </Card>
    )
  }

  const report = reportResp?.report

  const renderClarificationGroup = (
    title: string,
    items: ReportClarificationItem[],
  ) => (
    <div className="space-y-2">
      <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
        {title} ({items.length})
      </h4>
      {items.length === 0 ? (
        <p className="text-xs text-slate-500">None.</p>
      ) : (
        <div className="space-y-2">
          {items.map((item) => {
            const isEditing = editingAnswerId === item.id
            return (
              <div
                key={item.id}
                className="rounded-lg border border-slate-200 bg-slate-50/60 p-3 text-xs"
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <p className="font-medium text-slate-900">{item.question_text}</p>
                  <div className="flex items-center gap-1.5">
                    <Badge variant={statusBadgeVariant(item.priority)}>
                      {item.priority}
                    </Badge>
                    <Badge variant={statusBadgeVariant(item.status)}>
                      {item.status.replace(/_/g, ' ')}
                    </Badge>
                  </div>
                </div>
                {isEditing ? (
                  <div className="mt-2.5 space-y-2">
                    <textarea
                      rows={3}
                      value={draftAnswer}
                      onChange={(e) => setDraftAnswer(e.target.value)}
                      placeholder="Record the client's answer here…"
                      aria-label={`Answer for ${item.question_text}`}
                      className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs text-slate-900 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20"
                    />
                    <div className="flex flex-wrap items-center gap-2">
                      <select
                        value={draftAnswerStatus}
                        onChange={(e) =>
                          setDraftAnswerStatus(e.target.value as ClarificationStatus)
                        }
                        aria-label="Clarification status"
                        className="h-8 rounded-lg border border-slate-300 bg-white px-2 text-xs text-slate-900"
                      >
                        <option value="answered">Answered</option>
                        <option value="needs_more_info">Needs More Info</option>
                        <option value="pending_approval">Pending Approval</option>
                        <option value="unanswered">Unanswered</option>
                      </select>
                      <Button
                        size="sm"
                        onClick={() => void handleSaveAnswer(item)}
                        disabled={busyId === item.id}
                      >
                        <Save className="h-3.5 w-3.5" aria-hidden="true" />
                        Save Answer
                      </Button>
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => setEditingAnswerId(null)}
                      >
                        Cancel
                      </Button>
                    </div>
                  </div>
                ) : (
                  <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
                    <p className="text-slate-600">
                      <span className="font-semibold text-slate-700">Answer:</span>{' '}
                      {item.answer_text || 'To Be Confirmed'}
                    </p>
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => startEditAnswer(item)}
                    >
                      {item.answer_text ? 'Edit Answer' : 'Record Answer'}
                    </Button>
                  </div>
                )}
              </div>
            )
          })}
        </div>
      )}
    </div>
  )

  return (
    <div className="space-y-6">
      {/* Top Action Header */}
      <Card padding="lg" className="space-y-4">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-lg font-semibold text-slate-900">
                Final Project Report
              </h2>
              {reportResp && (
                <Badge variant="blue">Version {reportResp.version}</Badge>
              )}
              {report && (
                <Badge variant="neutral">Readiness: {report.readiness}</Badge>
              )}
            </div>
            <p className="text-sm text-slate-600">
              Combines verified conversation requirements, clarification answers, decisions, roadmap, checklist progress, risks, and final brief into a downloadable PDF.
            </p>
          </div>

          <div className="flex shrink-0 flex-wrap items-center gap-2.5">
            {versions.length > 1 && reportResp && (
              <select
                value={reportResp.id}
                onChange={(e) => void handleSelectVersion(e.target.value)}
                aria-label="Report version"
                className="h-9 rounded-lg border border-slate-300 bg-white px-3 text-xs font-medium text-slate-700"
              >
                {versions.map((v) => (
                  <option key={v.id} value={v.id}>
                    Version {v.version} ({new Date(v.created_at).toLocaleDateString()})
                  </option>
                ))}
              </select>
            )}
            <Button
              variant={reportResp ? 'secondary' : 'primary'}
              onClick={() => void handleGenerate()}
              disabled={isGenerating}
            >
              {isGenerating ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                  Generating…
                </>
              ) : reportResp ? (
                <>
                  <RefreshCw className="h-4 w-4" aria-hidden="true" />
                  Regenerate Report
                </>
              ) : (
                <>
                  <FileText className="h-4 w-4" aria-hidden="true" />
                  Generate Final Project Report
                </>
              )}
            </Button>
            {reportResp && (
              <Button
                onClick={() => void handleDownloadPdf()}
                disabled={isDownloadingPdf}
              >
                {isDownloadingPdf ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                    Preparing PDF…
                  </>
                ) : (
                  <>
                    <Download className="h-4 w-4" aria-hidden="true" />
                    Download Complete Project Report (PDF)
                  </>
                )}
              </Button>
            )}
          </div>
        </div>

        {error && (
          <div
            role="alert"
            className="flex items-start gap-2 rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-800"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{error}</span>
          </div>
        )}
        {success && (
          <div
            role="status"
            className="flex items-start gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-xs text-emerald-800"
          >
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{success}</span>
          </div>
        )}
      </Card>

      {!report && (
        <EmptyState
          title="Ready to generate your final project report"
          description="Click 'Generate Final Project Report' above to compile actual saved project data into a versioned report with persistent checklist tracking and multi-page PDF export."
          icon={<FileText className="h-5 w-5" aria-hidden="true" />}
        />
      )}

      {report && (
        <>
          {report.data_warnings.length > 0 && (
            <div className="space-y-2">
              {report.data_warnings.map((w, i) => (
                <div
                  key={i}
                  className="flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900"
                >
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" aria-hidden="true" />
                  <span>{w}</span>
                </div>
              ))}
            </div>
          )}

          {/* Checklist Progress Summary */}
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            {[
              { label: 'Total Tasks', value: report.checklist.progress.total_tasks },
              { label: 'Completed', value: report.checklist.progress.completed_tasks },
              {
                label: 'Pending',
                value:
                  report.checklist.progress.pending_tasks +
                  report.checklist.progress.in_progress_tasks,
              },
              { label: 'Blocked', value: report.checklist.progress.blocked_tasks },
              {
                label: 'Completion',
                value: `${report.checklist.progress.completion_percentage.toFixed(1)}%`,
              },
            ].map((stat) => (
              <Card key={stat.label} padding="sm" className="text-center">
                <p className="text-xl font-semibold tabular-nums text-slate-900">
                  {stat.value}
                </p>
                <p className="mt-0.5 text-xs text-slate-500">{stat.label}</p>
              </Card>
            ))}
          </div>

          {/* Complete Project Overview */}
          <Card padding="lg" className="space-y-4">
            <h3 className="text-base font-semibold text-slate-900">
              Complete Project Overview
            </h3>
            <p className="text-sm leading-relaxed text-slate-700">
              {report.project_overview.description}
            </p>
            <div className="grid gap-4 md:grid-cols-2">
              <div>
                <h4 className="text-xs font-semibold text-slate-700">Objectives</h4>
                <ul className="mt-1 list-disc space-y-1 pl-4 text-xs text-slate-600">
                  {report.project_overview.objectives.map((x, i) => (
                    <li key={i}>{x}</li>
                  ))}
                </ul>
              </div>
              <div>
                <h4 className="text-xs font-semibold text-slate-700">Project Modules</h4>
                <ul className="mt-1 list-disc space-y-1 pl-4 text-xs text-slate-600">
                  {report.project_overview.project_modules.map((x, i) => (
                    <li key={i}>{x}</li>
                  ))}
                </ul>
              </div>
              <div>
                <h4 className="text-xs font-semibold text-slate-700">
                  Expected Deliverables
                </h4>
                <ul className="mt-1 list-disc space-y-1 pl-4 text-xs text-slate-600">
                  {report.project_overview.expected_deliverables.map((x, i) => (
                    <li key={i}>{x}</li>
                  ))}
                </ul>
              </div>
              <div>
                <h4 className="text-xs font-semibold text-slate-700">
                  Assumptions (Explicitly Labelled)
                </h4>
                <ul className="mt-1 list-disc space-y-1 pl-4 text-xs text-amber-800">
                  {report.project_overview.assumptions.map((x, i) => (
                    <li key={i}>{x}</li>
                  ))}
                </ul>
              </div>
            </div>
          </Card>

          {/* Requirements Breakdown Table */}
          <Card padding="lg" className="space-y-3">
            <h3 className="text-base font-semibold text-slate-900">
              Requirements Breakdown ({report.requirements_breakdown.length})
            </h3>
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-200 bg-slate-50 text-slate-700">
                    <th className="px-3 py-2 font-semibold">ID</th>
                    <th className="px-3 py-2 font-semibold">Requirement</th>
                    <th className="px-3 py-2 font-semibold">Category</th>
                    <th className="px-3 py-2 font-semibold">Priority</th>
                    <th className="px-3 py-2 font-semibold">Status</th>
                    <th className="px-3 py-2 font-semibold">Evidence</th>
                    <th className="px-3 py-2 font-semibold">Remaining Clarification</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {report.requirements_breakdown.map((row) => (
                    <tr key={`${row.id}-${row.name}`}>
                      <td className="px-3 py-2 font-mono text-[11px] text-slate-600">
                        {row.id}
                      </td>
                      <td className="px-3 py-2">
                        <p className="font-medium text-slate-900">{row.name}</p>
                        <p className="text-slate-500">{row.description}</p>
                      </td>
                      <td className="px-3 py-2 text-slate-600">{row.category}</td>
                      <td className="px-3 py-2">
                        <Badge variant={statusBadgeVariant(row.priority)}>
                          {row.priority}
                        </Badge>
                      </td>
                      <td className="px-3 py-2">
                        <Badge variant={statusBadgeVariant(row.status)}>
                          {row.status}
                        </Badge>
                      </td>
                      <td className="px-3 py-2 italic text-slate-600">
                        {row.evidence}
                      </td>
                      <td className="px-3 py-2 text-slate-600">
                        {row.remaining_clarification}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          {/* Interactive Persistent Checklist */}
          <Card padding="lg" className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="text-base font-semibold text-slate-900">
                  Interactive Project Checklist (PostgreSQL)
                </h3>
                <p className="text-xs text-slate-500">
                  Status updates persist immediately and remain reflected in PDF exports and regenerations.
                </p>
              </div>
              <Badge variant="blue">
                {report.checklist.progress.completed_tasks}/
                {report.checklist.progress.total_tasks} completed
              </Badge>
            </div>

            <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
              <div
                className="h-full rounded-full bg-blue-600 transition-all"
                style={{
                  width: `${report.checklist.progress.completion_percentage}%`,
                }}
              />
            </div>

            <div className="divide-y divide-slate-100 rounded-xl border border-slate-200">
              {report.checklist.items.map((item) => (
                <div
                  key={item.id}
                  className="flex flex-col gap-2 px-4 py-3 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-slate-900">{item.title}</p>
                    <p className="text-xs text-slate-500">
                      {item.phase} · {item.category}
                      {item.completion_source ? ` · Source: ${item.completion_source}` : ''}
                    </p>
                  </div>
                  <div className="flex shrink-0 items-center gap-2">
                    <Badge variant={statusBadgeVariant(item.status)}>
                      {item.status.replace(/_/g, ' ')}
                    </Badge>
                    <select
                      value={item.status}
                      disabled={busyId === item.id}
                      aria-label={`Status for ${item.title}`}
                      onChange={(e) =>
                        void handleChecklistStatusChange(
                          item.id,
                          e.target.value as ChecklistTaskStatus,
                        )
                      }
                      className="h-8 rounded-lg border border-slate-300 bg-white px-2 text-xs text-slate-800"
                    >
                      <option value="pending">Pending</option>
                      <option value="in_progress">In Progress</option>
                      <option value="completed">Completed</option>
                      <option value="blocked">Blocked</option>
                    </select>
                  </div>
                </div>
              ))}
            </div>

            <form
              onSubmit={(e) => void handleAddChecklistTask(e)}
              className="flex flex-col gap-2 sm:flex-row"
            >
              <input
                type="text"
                value={newTaskTitle}
                onChange={(e) => setNewTaskTitle(e.target.value)}
                placeholder="Add a custom checklist task…"
                aria-label="New checklist task title"
                className="h-9 flex-1 rounded-lg border border-slate-300 bg-white px-3 text-xs text-slate-900"
              />
              <select
                value={newTaskPhase}
                onChange={(e) => setNewTaskPhase(e.target.value)}
                aria-label="New task phase"
                className="h-9 rounded-lg border border-slate-300 bg-white px-2.5 text-xs text-slate-800"
              >
                <option>Requirement Finalization</option>
                <option>UI/UX Planning</option>
                <option>Architecture and Database Design</option>
                <option>Frontend Development</option>
                <option>Backend Development</option>
                <option>Integrations</option>
                <option>Testing and Quality Assurance</option>
                <option>Deployment</option>
                <option>Final Handover</option>
              </select>
              <Button type="submit" size="sm" disabled={isAddingTask || !newTaskTitle.trim()}>
                <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                Add Task
              </Button>
            </form>
          </Card>

          {/* Client Clarification Section */}
          <Card padding="lg" className="space-y-4">
            <h3 className="text-base font-semibold text-slate-900">
              Client Clarification &amp; Answers
            </h3>
            {renderClarificationGroup(
              'Answered Questions',
              report.client_clarification.answered,
            )}
            {renderClarificationGroup(
              'Unanswered Questions',
              report.client_clarification.unanswered,
            )}
            {renderClarificationGroup(
              'Questions Requiring Additional Information',
              report.client_clarification.needs_more_info,
            )}
            {renderClarificationGroup(
              'Waiting for Client Approval',
              report.client_clarification.pending_approval,
            )}
          </Card>

          {/* Decisions with History */}
          <Card padding="lg" className="space-y-4">
            <h3 className="text-base font-semibold text-slate-900">
              Project Decisions
            </h3>
            {[
              ...report.conversation_analysis.confirmed_decisions,
              ...report.conversation_analysis.unresolved_decisions,
            ].map((dec) => (
              <div
                key={dec.source_key}
                className="rounded-lg border border-slate-200 p-3 text-xs"
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2">
                      <Badge variant={statusBadgeVariant(dec.status)}>
                        {dec.status}
                      </Badge>
                      <span className="font-semibold text-slate-900">{dec.topic}</span>
                    </div>
                    <p className="mt-1 text-slate-700">{dec.statement}</p>
                    {dec.evidence && (
                      <p className="mt-1 italic text-slate-500">
                        Evidence: &ldquo;{dec.evidence}&rdquo;
                      </p>
                    )}
                  </div>
                  {dec.id && (
                    <div className="flex items-center gap-1.5">
                      {dec.history.length > 0 && (
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() =>
                            setExpandedHistoryId(
                              expandedHistoryId === dec.source_key ? null : dec.source_key,
                            )
                          }
                        >
                          <History className="h-3.5 w-3.5" aria-hidden="true" />
                          History ({dec.history.length})
                        </Button>
                      )}
                      <Button
                        size="sm"
                        variant="secondary"
                        disabled={busyId === dec.id}
                        onClick={() => void handleToggleDecision(dec)}
                      >
                        {dec.status === 'confirmed'
                          ? 'Mark Unresolved'
                          : 'Mark Confirmed'}
                      </Button>
                    </div>
                  )}
                </div>
                {expandedHistoryId === dec.source_key && (
                  <ul className="mt-2.5 space-y-1 border-t border-slate-100 pt-2 text-[11px] text-slate-500">
                    {dec.history.map((h, idx) => (
                      <li key={idx}>
                        [{h.status}] {h.statement} — {h.source}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            ))}
          </Card>

          {/* Risks & Next Actions */}
          <Card padding="lg" className="space-y-4">
            <div className="flex items-center gap-2">
              <ShieldAlert className="h-4 w-4 text-rose-600" aria-hidden="true" />
              <h3 className="text-base font-semibold text-slate-900">
                Risks, Dependencies &amp; Next Actions
              </h3>
            </div>
            <div className="grid gap-3 md:grid-cols-2">
              {[
                ...report.risks_and_dependencies.identified_risks,
                ...report.risks_and_dependencies.possible_risks,
              ].map((rk) => (
                <div
                  key={rk.id}
                  className="rounded-lg border border-slate-200 bg-slate-50/50 p-3 text-xs"
                >
                  <div className="flex flex-wrap items-center gap-1.5">
                    <Badge variant={rk.risk_type === 'identified' ? 'danger' : 'warning'}>
                      {rk.risk_type}
                    </Badge>
                    <Badge variant={statusBadgeVariant(rk.priority)}>
                      {rk.priority}
                    </Badge>
                  </div>
                  <p className="mt-1.5 font-semibold text-slate-900">{rk.description}</p>
                  <p className="mt-1 text-slate-600">{rk.why_it_matters}</p>
                  <p className="mt-1 text-slate-500">
                    <span className="font-semibold">Mitigation:</span>{' '}
                    {rk.suggested_mitigation}
                  </p>
                </div>
              ))}
            </div>
            <div className="border-t border-slate-100 pt-3">
              <h4 className="text-xs font-semibold text-slate-700">
                Recommended Next Actions
              </h4>
              <ul className="mt-1.5 list-disc space-y-1 pl-4 text-xs text-slate-700">
                {report.next_actions.map((act, i) => (
                  <li key={i}>{act}</li>
                ))}
              </ul>
            </div>
          </Card>

          {/* Final Consolidated Brief Summary */}
          <Card padding="lg" className="space-y-3">
            <h3 className="text-base font-semibold text-slate-900">
              Final Consolidated Project Brief
            </h3>
            <p className="text-sm text-slate-700">
              {report.final_project_brief.project_overview}
            </p>
            <dl className="grid gap-3 text-xs sm:grid-cols-2">
              <div>
                <dt className="font-semibold text-slate-700">Timeline</dt>
                <dd className="text-slate-600">{report.final_project_brief.timeline}</dd>
              </div>
              <div>
                <dt className="font-semibold text-slate-700">Acceptance Criteria</dt>
                <dd className="text-slate-600">
                  {report.final_project_brief.acceptance_criteria.join('; ')}
                </dd>
              </div>
              <div>
                <dt className="font-semibold text-slate-700">Constraints</dt>
                <dd className="text-slate-600">
                  {report.final_project_brief.constraints.join('; ')}
                </dd>
              </div>
              <div>
                <dt className="font-semibold text-slate-700">Unresolved Decisions</dt>
                <dd className="text-slate-600">
                  {report.final_project_brief.unresolved_decisions.join('; ')}
                </dd>
              </div>
            </dl>
          </Card>
        </>
      )}
    </div>
  )
}
