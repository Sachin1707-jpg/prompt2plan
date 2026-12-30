export type Priority = 'high' | 'medium' | 'low'

export type RiskSeverity = 'high' | 'medium' | 'low'

export type CompletenessLevel = 'low' | 'medium' | 'high'

export type WorkspaceTab =
  | 'input'
  | 'analysis'
  | 'brief'
  | 'questions'
  | 'checklist'
  | 'report'

export type PageRoute = 'landing' | 'workspace'

export interface EvidenceQuote {
  id: string
  quote: string
  sourceLabel: string
  relatedTo: string
}

export interface RequirementItem {
  id: string
  title: string
  detail: string
  category?: string
  evidenceQuote?: string
}

export interface MissingDecision {
  id: string
  topic: string
  reason: string
  impact: Priority
  owner: string
}

export interface VagueTerm {
  id: string
  term: string
  excerpt: string
  issue: string
  clarificationPrompt: string
}

export interface ScopeRisk {
  id: string
  title: string
  category: string
  severity: RiskSeverity
  description: string
  mitigation: string
}

export interface ClientQuestion {
  id: string
  question: string
  priority: Priority
  category: string
  context?: string
}

export interface ChecklistItem {
  id: string
  label: string
  completed: boolean
  category: string
}

export interface ResponsibilityGroup {
  client: string[]
  team: string[]
}

export interface UnresolvedDecision {
  id: string
  text: string
  resolved: boolean
  status?: 'unclear' | 'missing'
  reason?: string
}

export interface CustomBriefSection {
  id: string
  title: string
  content: string
}

export interface ProjectBrief {
  title: string
  clientName: string
  overview: string
  confirmedRequirements: string[]
  deliverables: string[]
  features: string[]
  constraints: string[]
  responsibilities: ResponsibilityGroup
  deadline: string
  deadlineNotes: string
  unresolvedDecisions: UnresolvedDecision[]
  clientQuestions: ClientQuestion[]
  acceptanceCriteria: string[]
  customSections: CustomBriefSection[]
}

export interface AnalysisSummary {
  projectTitle: string
  clientName: string
  projectType: string
  summary: string
  readinessLabel: 'Needs clarification' | 'Partially defined' | 'Ready to scope'
}

export interface CompletenessSummary {
  score: number
  level: CompletenessLevel
  confirmedCount: number
  unclearCount: number
  missingCount: number
  notes: string
  breakdown: Record<string, number>
  notApplicableCategories: string[]
}

export interface AnalysisResult {
  id: string
  conversationId?: string
  conversationTitle?: string
  sourceRequest: string
  generatedAt: string
  summary: AnalysisSummary
  completeness: CompletenessSummary
  confirmedRequirements: RequirementItem[]
  unclearRequirements: RequirementItem[]
  missingDecisions: MissingDecision[]
  vagueTerms: VagueTerm[]
  evidenceQuotes: EvidenceQuote[]
  deliverables: string[]
  scopeRisks: ScopeRisk[]
  brief: ProjectBrief
  checklist: ChecklistItem[]
}

export interface ExampleRequest {
  id: string
  title: string
  clientName: string
  category: string
  shortDescription: string
  rawText: string
}
