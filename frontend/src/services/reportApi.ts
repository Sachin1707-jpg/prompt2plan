import { AnalysisApiError, getApiBaseUrl } from './analysisApi'
import { getCurrentIdToken } from './firebase'

export type ChecklistTaskStatus = 'pending' | 'in_progress' | 'completed' | 'blocked'
export type TaskPriority = 'high' | 'medium' | 'low'
export type DecisionStatus = 'confirmed' | 'unresolved'
export type ClarificationStatus =
  | 'unanswered'
  | 'answered'
  | 'needs_more_info'
  | 'pending_approval'

export interface ReportDecisionItem {
  id: string | null
  source_key: string
  topic: string
  statement: string
  status: DecisionStatus
  evidence: string | null
  decided_by: string | null
  history: Array<{ timestamp: string; status: string; statement: string; source: string }>
  updated_at: string | null
}

export interface ReportChecklistItem {
  id: string
  source_key: string
  title: string
  description: string | null
  category: string
  phase: string
  priority: TaskPriority
  status: ChecklistTaskStatus
  completion_source: string | null
  sort_order: number
  updated_at: string
}

export interface ReportClarificationItem {
  id: string
  question_id: string
  question_text: string
  category: string
  priority: TaskPriority
  status: ClarificationStatus
  answer_text: string | null
  source: string | null
  updated_at: string
}

export interface ProjectReportPayload {
  project_name: string
  generated_at: string
  version: number
  readiness: string
  completeness_score: number | null
  completeness_notes: string | null
  conversation_analysis: {
    total_messages: number
    user_messages: number
    assistant_messages: number
    original_request: string
    conversation_highlights: string[]
    confirmed_requirements: Array<{
      id: string
      title: string
      category: string
      evidence: string | null
      source: string
      description: string
    }>
    unclear_requirements: Array<{
      id: string
      title: string
      category: string
      what_is_unclear: string
      evidence: string | null
      resolution_question: string
    }>
    missing_information: Array<{
      id: string
      topic: string
      category: string
      reason: string
      priority: TaskPriority
    }>
    completed_work: Array<{
      id: string
      title: string
      category: string
      status: string
      source: string | null
    }>
    pending_work: Array<{
      id: string
      title: string
      category: string
      status: string
      source: string | null
    }>
    confirmed_decisions: ReportDecisionItem[]
    unresolved_decisions: ReportDecisionItem[]
  }
  project_overview: {
    project_name: string
    project_type: string
    description: string
    problem_statement: string
    objectives: string[]
    target_users: string[]
    main_functionalities: string[]
    user_roles: string[]
    project_modules: string[]
    expected_deliverables: string[]
    technical_requirements: string[]
    constraints: string[]
    dependencies: string[]
    assumptions: string[]
    out_of_scope_items: string[]
  }
  requirements_breakdown: Array<{
    id: string
    name: string
    description: string
    category: string
    priority: TaskPriority
    status: 'confirmed' | 'unclear' | 'missing'
    evidence: string
    remaining_clarification: string
  }>
  project_scope: {
    must_be_built: string[]
    explicitly_included: string[]
    explicitly_excluded: string[]
    needs_client_approval: string[]
    not_yet_decided: string[]
    confirmed_scope: string[]
    proposed_scope: string[]
  }
  development_roadmap: {
    timeline_status: string
    phases: string[]
    tasks: Array<{
      task_id: string
      phase: string
      name: string
      description: string
      priority: TaskPriority
      dependencies: string[]
      status: ChecklistTaskStatus
      timeline: string
      expected_output: string
      completion_criteria: string
    }>
  }
  checklist: {
    progress: {
      total_tasks: number
      completed_tasks: number
      in_progress_tasks: number
      pending_tasks: number
      blocked_tasks: number
      completion_percentage: number
    }
    items: ReportChecklistItem[]
  }
  client_clarification: {
    answered: ReportClarificationItem[]
    unanswered: ReportClarificationItem[]
    needs_more_info: ReportClarificationItem[]
    pending_approval: ReportClarificationItem[]
    email_communications_summary: string[]
  }
  risks_and_dependencies: {
    identified_risks: Array<{
      id: string
      risk_type: 'identified' | 'possible'
      description: string
      why_it_matters: string
      potential_impact: string
      priority: TaskPriority
      suggested_mitigation: string
    }>
    possible_risks: Array<{
      id: string
      risk_type: 'identified' | 'possible'
      description: string
      why_it_matters: string
      potential_impact: string
      priority: TaskPriority
      suggested_mitigation: string
    }>
    dependencies: string[]
  }
  final_project_brief: {
    project_overview: string
    objectives: string[]
    confirmed_scope: string[]
    features: string[]
    modules: string[]
    deliverables: string[]
    technical_requirements: string[]
    constraints: string[]
    acceptance_criteria: string[]
    unresolved_decisions: string[]
    timeline: string
    responsibilities_client: string[]
    responsibilities_team: string[]
  }
  next_actions: string[]
  data_warnings: string[]
}

export interface ProjectReportResponse {
  id: string
  conversation_id: string
  version: number
  title: string
  source_message_count: number
  created_at: string
  updated_at: string
  report: ProjectReportPayload
}

export interface ProjectReportVersionSummary {
  id: string
  version: number
  title: string
  source_message_count: number
  created_at: string
}

async function reportFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const token = await getCurrentIdToken()
  if (!token) {
    throw new AnalysisApiError(
      'Your session could not be verified. Please log in again.',
      { status: 401, code: 'unauthorized' },
    )
  }

  let response: Response
  try {
    response = await fetch(`${getApiBaseUrl()}${path}`, {
      ...init,
      headers: {
        ...(init.body ? { 'Content-Type': 'application/json' } : {}),
        Authorization: `Bearer ${token}`,
        ...(init.headers ?? {}),
      },
    })
  } catch {
    throw new AnalysisApiError(
      `Could not reach the Prompt2Plan backend at ${getApiBaseUrl()}.`,
      { code: 'network_error' },
    )
  }

  if (!response.ok) {
    let message = `Request failed with HTTP status ${response.status}.`
    let code: string | undefined
    try {
      const body = (await response.json()) as {
        error?: { code?: string; message?: string }
      }
      if (body?.error?.message) message = body.error.message
      code = body?.error?.code
    } catch {
      // keep fallback
    }
    throw new AnalysisApiError(message, { status: response.status, code })
  }

  return response
}

export async function generateProjectReport(
  conversationId: string,
): Promise<ProjectReportResponse> {
  const resp = await reportFetch(
    `/api/reports/conversations/${encodeURIComponent(conversationId)}/generate`,
    { method: 'POST' },
  )
  return (await resp.json()) as ProjectReportResponse
}

export async function getLatestProjectReport(
  conversationId: string,
): Promise<ProjectReportResponse | null> {
  try {
    const resp = await reportFetch(
      `/api/reports/conversations/${encodeURIComponent(conversationId)}/latest`,
    )
    return (await resp.json()) as ProjectReportResponse
  } catch (err) {
    if (err instanceof AnalysisApiError && err.status === 404) return null
    throw err
  }
}

export async function listReportVersions(
  conversationId: string,
): Promise<ProjectReportVersionSummary[]> {
  const resp = await reportFetch(
    `/api/reports/conversations/${encodeURIComponent(conversationId)}/versions`,
  )
  return (await resp.json()) as ProjectReportVersionSummary[]
}

export async function getReportById(
  reportId: string,
): Promise<ProjectReportResponse> {
  const resp = await reportFetch(`/api/reports/${encodeURIComponent(reportId)}`)
  return (await resp.json()) as ProjectReportResponse
}

export async function downloadProjectReportPdf(
  reportId: string,
  fallbackTitle: string,
  version: number,
): Promise<void> {
  const resp = await reportFetch(
    `/api/reports/${encodeURIComponent(reportId)}/pdf`,
    { headers: { Accept: 'application/pdf' } },
  )
  const blob = await resp.blob()
  const disposition = resp.headers.get('Content-Disposition') ?? ''
  const match = disposition.match(/filename="?([^";]+)"?/i)
  const safeSlug = fallbackTitle
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '')
    .slice(0, 60)
  const filename = match?.[1] || `${safeSlug || 'project-report'}-v${version}.pdf`

  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}

export async function updateReportChecklistItem(
  itemId: string,
  patch: { status?: ChecklistTaskStatus; title?: string; completion_source?: string },
): Promise<ReportChecklistItem> {
  const resp = await reportFetch(
    `/api/reports/checklist/${encodeURIComponent(itemId)}`,
    { method: 'PATCH', body: JSON.stringify(patch) },
  )
  return (await resp.json()) as ReportChecklistItem
}

export async function addReportChecklistItem(
  conversationId: string,
  payload: {
    title: string
    category?: string
    phase?: string
    priority?: TaskPriority
  },
): Promise<ReportChecklistItem> {
  const resp = await reportFetch(
    `/api/reports/conversations/${encodeURIComponent(conversationId)}/checklist`,
    { method: 'POST', body: JSON.stringify(payload) },
  )
  return (await resp.json()) as ReportChecklistItem
}

export async function saveClarificationAnswer(
  clarificationId: string,
  payload: { answer_text: string; status: ClarificationStatus; source?: string },
): Promise<ReportClarificationItem> {
  const resp = await reportFetch(
    `/api/reports/clarifications/${encodeURIComponent(clarificationId)}`,
    { method: 'PATCH', body: JSON.stringify(payload) },
  )
  return (await resp.json()) as ReportClarificationItem
}

export async function updateProjectDecision(
  decisionId: string,
  payload: { status?: DecisionStatus; statement?: string; decided_by?: string },
): Promise<ReportDecisionItem> {
  const resp = await reportFetch(
    `/api/reports/decisions/${encodeURIComponent(decisionId)}`,
    { method: 'PATCH', body: JSON.stringify(payload) },
  )
  return (await resp.json()) as ReportDecisionItem
}
