import type {
  AnalysisResult,
  CompletenessLevel,
  Priority,
  ProjectBrief,
  RiskSeverity,
} from '../types/brief'
import { getCurrentIdToken } from './firebase'
import type { AudioProvenancePayload } from './audioApi'

export const MAX_REQUEST_LENGTH = 10000
const API_TIMEOUT_MS = 60000
const DEFAULT_API_BASE_URL = 'http://localhost:8000'
const TBC = 'To be confirmed'

export type ApiRequirementStatus = 'confirmed' | 'unclear' | 'missing'
export type ApiReadiness = 'needs_clarification' | 'partially_defined' | 'ready_to_scope'

export interface ApiRequirement {
  id: string
  text: string
  category: string
  status: ApiRequirementStatus
  evidence: string | null
  reason: string
}

export interface ApiVagueTerm {
  term: string
  excerpt: string
  issue: string
  suggestion: string
}

export interface ApiProjectSummary {
  title: string
  project_type: string
  overview: string
  readiness: ApiReadiness
}

export interface ApiResponsibilities {
  client: string[]
  team: string[]
}

export interface ApiClientQuestion {
  id: string
  question: string
  priority: Priority
  category: string
  reason: string
}

export interface ApiChecklistItem {
  id: string
  text: string
  category: string
  completed: boolean
}

export interface ApiScopeRisk {
  id: string
  title: string
  category: string
  severity: RiskSeverity
  description: string
  mitigation: string
}

export interface ApiCompletenessScore {
  score: number
  level: CompletenessLevel
  confirmed_count: number
  unclear_count: number
  missing_count: number
  notes: string
  breakdown?: Record<string, number>
  not_applicable_categories?: string[]
}

export interface ApiBriefOverview {
  title: string
  project_type: string
  summary: string
}

export interface ApiBriefTimeline {
  deadline: string
  notes: string
}

export interface ApiBriefUnresolvedDecision {
  id: string
  text: string
  status: 'unclear' | 'missing'
  reason: string
  resolved: boolean
}

export interface ApiGeneratedBrief {
  project_overview: ApiBriefOverview
  confirmed_requirements: string[]
  deliverables: string[]
  features: string[]
  constraints: string[]
  responsibilities: ApiResponsibilities
  timeline: ApiBriefTimeline
  unresolved_decisions: ApiBriefUnresolvedDecision[]
  client_questions: ApiClientQuestion[]
  acceptance_criteria: string[]
  checklist: ApiChecklistItem[]
}

export interface ApiAnalyzeResponse {
  original_request: string
  summary: ApiProjectSummary
  requirements: ApiRequirement[]
  vague_terms: ApiVagueTerm[]
  deliverables: string[]
  responsibilities: ApiResponsibilities
  constraints: string[]
  questions: ApiClientQuestion[]
  checklist: ApiChecklistItem[]
  completeness: ApiCompletenessScore
  scope_risks: ApiScopeRisk[]
  generated_brief: ApiGeneratedBrief | null
  conversation_id?: string | null
  conversation_title?: string | null
  user_message_id?: string | null
  assistant_message_id?: string | null
}

interface ApiErrorBody {
  error?: {
    code?: string
    message?: string
    details?: Array<{ field?: string; message?: string }>
  }
  detail?: string
}

export class AnalysisApiError extends Error {
  readonly status?: number
  readonly code?: string

  constructor(message: string, options?: { status?: number; code?: string }) {
    super(message)
    this.name = 'AnalysisApiError'
    this.status = options?.status
    this.code = options?.code
  }
}

export function getApiBaseUrl(): string {
  const configured = import.meta.env.VITE_API_BASE_URL?.trim()
  return (configured || DEFAULT_API_BASE_URL).replace(/\/+$/, '')
}

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function isValidApiResponse(payload: unknown): payload is ApiAnalyzeResponse {
  if (!isObject(payload)) return false
  return (
    typeof payload.original_request === 'string' &&
    isObject(payload.summary) &&
    typeof payload.summary.title === 'string' &&
    Array.isArray(payload.requirements) &&
    Array.isArray(payload.vague_terms) &&
    Array.isArray(payload.deliverables) &&
    isObject(payload.responsibilities) &&
    Array.isArray(payload.constraints) &&
    Array.isArray(payload.questions) &&
    Array.isArray(payload.checklist) &&
    isObject(payload.completeness) &&
    typeof payload.completeness.score === 'number' &&
    Array.isArray(payload.scope_risks)
  )
}

function mapReadinessLabel(
  readiness: ApiReadiness,
): AnalysisResult['summary']['readinessLabel'] {
  if (readiness === 'ready_to_scope') return 'Ready to scope'
  if (readiness === 'partially_defined') return 'Partially defined'
  return 'Needs clarification'
}

export function mapApiResponseToAnalysisResult(
  data: ApiAnalyzeResponse,
  overrideId?: string,
): AnalysisResult {
  const confirmed = data.requirements.filter((r) => r.status === 'confirmed')
  const unclear = data.requirements.filter((r) => r.status === 'unclear')
  const missing = data.requirements.filter((r) => r.status === 'missing')

  const evidenceQuotes = [...confirmed, ...unclear]
    .filter((req): req is ApiRequirement & { evidence: string } => Boolean(req.evidence))
    .map((req, index) => ({
      id: `ev-${index + 1}`,
      quote: req.evidence,
      sourceLabel: req.status === 'confirmed' ? 'Confirmed quote' : 'Unclear quote',
      relatedTo: `${req.text} (${req.category})`,
    }))

  const generated = data.generated_brief

  const brief: ProjectBrief = generated
    ? {
        title: generated.project_overview.title || data.summary.title,
        clientName: TBC,
        overview: generated.project_overview.summary || data.summary.overview,
        confirmedRequirements: [...generated.confirmed_requirements],
        deliverables: [...generated.deliverables],
        features: [...generated.features],
        constraints: [...generated.constraints],
        responsibilities: {
          client: [...generated.responsibilities.client],
          team: [...generated.responsibilities.team],
        },
        deadline: generated.timeline.deadline || TBC,
        deadlineNotes: generated.timeline.notes || '',
        unresolvedDecisions: generated.unresolved_decisions.map((d) => ({
          id: d.id,
          text: d.text,
          resolved: d.resolved,
          status: d.status,
          reason: d.reason,
        })),
        clientQuestions: generated.client_questions.map((q) => ({
          id: q.id,
          question: q.question,
          priority: q.priority,
          category: q.category,
          context: q.reason,
        })),
        acceptanceCriteria: [...generated.acceptance_criteria],
        customSections: [],
      }
    : {
        title: data.summary.title,
        clientName: TBC,
        overview: data.summary.overview,
        confirmedRequirements: confirmed.map((r) => r.text),
        deliverables: data.deliverables.length > 0 ? [...data.deliverables] : [TBC],
        features: confirmed.length > 0 ? confirmed.map((r) => r.text) : [TBC],
        constraints: data.constraints.length > 0 ? [...data.constraints] : [TBC],
        responsibilities: {
          client:
            data.responsibilities.client.length > 0
              ? [...data.responsibilities.client]
              : [TBC],
          team:
            data.responsibilities.team.length > 0
              ? [...data.responsibilities.team]
              : [TBC],
        },
        deadline: TBC,
        deadlineNotes: '',
        unresolvedDecisions: [...unclear, ...missing].map((r, idx) => ({
          id: `dec-${idx + 1}`,
          text: r.text,
          resolved: false,
          status: r.status === 'unclear' ? 'unclear' : 'missing',
          reason: r.reason,
        })),
        clientQuestions: data.questions.map((q) => ({
          id: q.id,
          question: q.question,
          priority: q.priority,
          category: q.category,
          context: q.reason,
        })),
        acceptanceCriteria: [TBC],
        customSections: [],
      }

  const checklistSource = generated?.checklist ?? data.checklist

  return {
    id: overrideId || data.conversation_id || `analysis-${Date.now()}`,
    conversationId: data.conversation_id ?? undefined,
    conversationTitle: data.conversation_title ?? undefined,
    sourceRequest: data.original_request,
    generatedAt: new Date().toISOString(),
    summary: {
      projectTitle: data.summary.title,
      clientName: TBC,
      projectType: data.summary.project_type,
      summary: data.summary.overview,
      readinessLabel: mapReadinessLabel(data.summary.readiness),
    },
    completeness: {
      score: data.completeness.score,
      level: data.completeness.level,
      confirmedCount: data.completeness.confirmed_count,
      unclearCount: data.completeness.unclear_count,
      missingCount: data.completeness.missing_count,
      notes: data.completeness.notes,
      breakdown: data.completeness.breakdown ?? {},
      notApplicableCategories: data.completeness.not_applicable_categories ?? [],
    },
    confirmedRequirements: confirmed.map((r) => ({
      id: r.id,
      title: r.text,
      detail: r.reason,
      category: r.category,
      evidenceQuote: r.evidence ?? undefined,
    })),
    unclearRequirements: unclear.map((r) => ({
      id: r.id,
      title: r.text,
      detail: r.reason,
      category: r.category,
      evidenceQuote: r.evidence ?? undefined,
    })),
    missingDecisions: missing.map((r) => ({
      id: r.id,
      topic: r.text,
      reason: r.reason,
      impact: ['Payments', 'Authentication', 'Timeline', 'Budget', 'Compliance', 'Integrations'].includes(
        r.category,
      )
        ? 'high'
        : 'medium',
      owner: r.category,
    })),
    vagueTerms: data.vague_terms.map((item, idx) => ({
      id: `vt-${idx + 1}`,
      term: item.term,
      excerpt: item.excerpt,
      issue: item.issue,
      clarificationPrompt: item.suggestion,
    })),
    evidenceQuotes,
    deliverables: [...data.deliverables],
    scopeRisks: data.scope_risks.map((risk) => ({
      id: risk.id,
      title: risk.title,
      category: risk.category,
      severity: risk.severity,
      description: risk.description,
      mitigation: risk.mitigation,
    })),
    brief,
    checklist: checklistSource.map((item) => ({
      id: item.id,
      label: item.text,
      category: item.category,
      completed: item.completed,
    })),
  }
}

export interface AnalyzeSubmissionOptions {
  conversationId?: string
  inputSource?: 'text' | 'audio'
  audioMetadata?: AudioProvenancePayload
}

export async function analyzeProjectRequest(
  projectRequest: string,
  conversationIdOrOptions?: string | AnalyzeSubmissionOptions,
): Promise<AnalysisResult> {
  const options: AnalyzeSubmissionOptions =
    typeof conversationIdOrOptions === 'string'
      ? { conversationId: conversationIdOrOptions }
      : conversationIdOrOptions ?? {}
  const conversationId = options.conversationId
  const trimmed = projectRequest.trim()
  if (!trimmed) {
    throw new AnalysisApiError(
      'Please paste a client project request before clicking Analyse.',
      { code: 'empty_request' },
    )
  }
  if (trimmed.length > MAX_REQUEST_LENGTH) {
    throw new AnalysisApiError(
      `Project request must not exceed ${MAX_REQUEST_LENGTH.toLocaleString()} characters.`,
      { code: 'request_too_long' },
    )
  }

  const idToken = await getCurrentIdToken()
  if (!idToken) {
    throw new AnalysisApiError(
      'Your session could not be verified. Please log in again.',
      { status: 401, code: 'unauthorized' },
    )
  }

  const controller = new AbortController()
  const timeoutId = window.setTimeout(() => controller.abort(), API_TIMEOUT_MS)

  let response: Response
  try {
    response = await fetch(`${getApiBaseUrl()}/api/analyze`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
        Authorization: `Bearer ${idToken}`,
      },
      body: JSON.stringify({
        project_request: trimmed,
        ...(conversationId ? { conversation_id: conversationId } : {}),
        ...(options.inputSource ? { input_source: options.inputSource } : {}),
        ...(options.audioMetadata ? { audio_metadata: options.audioMetadata } : {}),
      }),
      signal: controller.signal,
    })
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') {
      throw new AnalysisApiError(
        'The analysis request timed out. Please try again.',
        { code: 'timeout' },
      )
    }
    throw new AnalysisApiError(
      `Could not reach the Prompt2Plan backend at ${getApiBaseUrl()}. Make sure FastAPI is running and CORS is configured.`,
      { code: 'network_error' },
    )
  } finally {
    window.clearTimeout(timeoutId)
  }

  let body: unknown
  try {
    body = await response.json()
  } catch {
    throw new AnalysisApiError(
      'The backend returned an unreadable response.',
      { status: response.status, code: 'invalid_json' },
    )
  }

  if (!response.ok) {
    const errBody = body as ApiErrorBody
    const message =
      errBody?.error?.message ||
      errBody?.detail ||
      `Analysis failed with HTTP status ${response.status}.`
    throw new AnalysisApiError(message, {
      status: response.status,
      code: errBody?.error?.code,
    })
  }

  if (!isValidApiResponse(body)) {
    throw new AnalysisApiError(
      'The backend response did not match the expected Prompt2Plan schema.',
      { status: response.status, code: 'invalid_response_schema' },
    )
  }

  return mapApiResponseToAnalysisResult(body)
}
