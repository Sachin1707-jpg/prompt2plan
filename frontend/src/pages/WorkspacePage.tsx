import { useEffect, useState, type ReactNode } from 'react'
import {
  AlertCircle,
  CheckCircle2,
  CheckSquare,
  FileEdit,
  FileInput,
  FileText,
  HelpCircle,
  LayoutDashboard,
  Plus,
  X,
} from 'lucide-react'
import { useSearchParams } from 'react-router-dom'
import { AnalysisDashboard } from '../components/analysis/AnalysisDashboard'
import { ClientQuestions } from '../components/brief/ClientQuestions'
import { ProjectBriefEditor } from '../components/brief/ProjectBriefEditor'
import { ChecklistPanel } from '../components/checklist/ChecklistPanel'
import { Button } from '../components/common/Button'
import { EmptyState } from '../components/common/EmptyState'
import { LoadingState } from '../components/common/LoadingState'
import { RequestInputPanel } from '../components/dashboard/RequestInputPanel'
import { EmailComposerModal } from '../components/email/EmailComposerModal'
import { FinalReportPanel } from '../components/report/FinalReportPanel'
import type { AudioProvenancePayload } from '../services/audioApi'
import type { EmailDraft } from '../services/emailApi'
import type {
  AnalysisResult,
  ChecklistItem,
  ProjectBrief,
  WorkspaceTab,
} from '../types/brief'
import { cn } from '../utils/cn'

interface WorkspacePageProps {
  activeTab: WorkspaceTab
  onSelectTab: (tab: WorkspaceTab) => void
  onNewAnalysis: () => void
  requestText: string
  onChangeRequestText: (value: string) => void
  onAnalyse: () => void
  onAnalyseFromAudio: (
    approvedProjectRequest: string,
    provenance: AudioProvenancePayload,
  ) => void
  onClearRequest: () => void
  analysis: AnalysisResult | null
  conversationId?: string
  emailDrafts: EmailDraft[]
  onEmailDraftsChanged: (drafts: EmailDraft[]) => void
  brief: ProjectBrief | null
  onUpdateBrief: (
    updater: ProjectBrief | ((prev: ProjectBrief) => ProjectBrief),
  ) => void
  onResetBriefToOriginal: () => void
  hasUnsavedBriefChanges: boolean
  lastSavedLabel: string | null
  isLoading: boolean
  error: string | null
  onDismissError: () => void
  checklistItems: ChecklistItem[]
  checklistCompletedCount: number
  onToggleChecklist: (id: string) => void
  onUpdateChecklist: (
    id: string,
    patch: Partial<Pick<ChecklistItem, 'label' | 'category'>>,
  ) => void
  onAddChecklist: (label: string, category: string) => void
  onRemoveChecklist: (id: string) => void
}

const tabItems: Array<{
  id: WorkspaceTab
  label: string
  icon: typeof FileInput
}> = [
  { id: 'input', label: 'Request input', icon: FileInput },
  { id: 'analysis', label: 'Analysis dashboard', icon: LayoutDashboard },
  { id: 'brief', label: 'Project brief', icon: FileEdit },
  { id: 'questions', label: 'Client questions', icon: HelpCircle },
  { id: 'checklist', label: 'Checklist', icon: CheckSquare },
  { id: 'report', label: 'Final report', icon: FileText },
]

const tabTitles: Record<WorkspaceTab, string> = {
  input: 'New Project Analysis',
  analysis: 'Analysis dashboard',
  brief: 'Project brief editor',
  questions: 'Client questions',
  checklist: 'Pre-kickoff checklist',
  report: 'Final project report',
}

export function WorkspacePage({
  activeTab,
  onSelectTab,
  onNewAnalysis,
  requestText,
  onChangeRequestText,
  onAnalyse,
  onAnalyseFromAudio,
  onClearRequest,
  analysis,
  conversationId,
  emailDrafts,
  onEmailDraftsChanged,
  brief,
  onUpdateBrief,
  onResetBriefToOriginal,
  hasUnsavedBriefChanges,
  lastSavedLabel,
  isLoading,
  error,
  onDismissError,
  checklistItems,
  checklistCompletedCount,
  onToggleChecklist,
  onUpdateChecklist,
  onAddChecklist,
  onRemoveChecklist,
}: WorkspacePageProps) {
  const [emailModalOpen, setEmailModalOpen] = useState(false)
  const [searchParams, setSearchParams] = useSearchParams()
  const [gmailNotice, setGmailNotice] = useState<{
    type: 'success' | 'error'
    message: string
  } | null>(null)

  useEffect(() => {
    const gmailParam = searchParams.get('gmail')
    if (!gmailParam) return

    if (gmailParam === 'connected') {
      setGmailNotice({
        type: 'success',
        message: 'Gmail account connected. You can now send clarification emails directly from your Gmail address.',
      })
    } else if (gmailParam === 'error') {
      const reason = searchParams.get('reason') ?? 'oauth_failed'
      const reasonMessages: Record<string, string> = {
        access_denied: 'Gmail connection was cancelled. Grant send access to send emails from your Gmail account.',
        invalid_state: 'Gmail authorization session expired or was already used. Please try connecting again.',
        missing_refresh_token: 'Google did not return offline access permission. Please remove existing app access in your Google Account and reconnect.',
        missing_gmail_scope: 'Gmail send permission was not granted. Please reconnect and allow sending email.',
        server_config_error: 'Google OAuth server configuration is invalid. Check redirect URI and client credentials.',
      }
      setGmailNotice({
        type: 'error',
        message:
          reasonMessages[reason] ??
          'Unable to connect your Gmail account. Please try again.',
      })
    }

    const next = new URLSearchParams(searchParams)
    next.delete('gmail')
    next.delete('reason')
    setSearchParams(next, { replace: true })
  }, [searchParams, setSearchParams])

  const analysisIssuesCount = analysis
    ? analysis.unclearRequirements.length +
      analysis.missingDecisions.length +
      analysis.scopeRisks.length
    : 0

  const getCount = (tabId: WorkspaceTab): number | null => {
    if (!analysis) return null
    if (tabId === 'analysis' && analysisIssuesCount > 0) return analysisIssuesCount
    if (tabId === 'questions' && (brief?.clientQuestions.length ?? 0) > 0) {
      return brief?.clientQuestions.length ?? null
    }
    if (tabId === 'checklist') {
      const remaining = Math.max(0, checklistItems.length - checklistCompletedCount)
      return remaining > 0 ? remaining : null
    }
    return null
  }

  const pageTitle =
    analysis && activeTab !== 'input'
      ? `${tabTitles[activeTab]} — ${analysis.summary.projectTitle}`
      : tabTitles[activeTab]

  const renderEmptyTab = (
    title: string,
    description: string,
    icon: ReactNode,
  ) => (
    <EmptyState
      title={title}
      description={description}
      icon={icon}
      action={
        <Button onClick={() => onSelectTab('input')}>
          Go to request input
        </Button>
      }
    />
  )

  return (
    <div className="flex flex-col">
      <div className="border-b border-slate-200 bg-white px-4 py-4 sm:px-6 lg:px-8">
        <div className="mx-auto flex max-w-5xl flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <h1 className="truncate text-lg font-semibold tracking-tight text-slate-900">
            {pageTitle}
          </h1>
          <Button size="sm" variant="secondary" onClick={onNewAnalysis}>
            <Plus className="h-3.5 w-3.5" aria-hidden="true" />
            New analysis
          </Button>
        </div>

        <nav
          aria-label="Workspace sections"
          className="mx-auto mt-3 flex max-w-5xl gap-1 overflow-x-auto pb-0.5"
        >
          {tabItems.map((item) => {
            const Icon = item.icon
            const isActive = activeTab === item.id
            const badgeCount = getCount(item.id)
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onSelectTab(item.id)}
                aria-current={isActive ? 'page' : undefined}
                className={cn(
                  'inline-flex shrink-0 cursor-pointer items-center gap-2 rounded-lg px-3 py-1.5 text-xs font-medium transition-colors sm:text-sm',
                  isActive
                    ? 'bg-blue-50 text-blue-700'
                    : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900',
                )}
              >
                <Icon
                  className={cn(
                    'h-4 w-4 shrink-0',
                    isActive ? 'text-blue-600' : 'text-slate-500',
                  )}
                  aria-hidden="true"
                />
                <span>{item.label}</span>
                {badgeCount !== null && (
                  <span
                    className={cn(
                      'rounded-full px-1.5 py-0.5 text-[11px] font-semibold tabular-nums',
                      isActive
                        ? 'bg-blue-100 text-blue-700'
                        : 'bg-slate-200/80 text-slate-700',
                    )}
                  >
                    {badgeCount}
                  </span>
                )}
              </button>
            )
          })}
        </nav>
      </div>

      <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-6 sm:px-6 lg:px-8">
        {gmailNotice && (
          <div
            role={gmailNotice.type === 'error' ? 'alert' : 'status'}
            className={cn(
              'mb-5 flex items-start justify-between gap-3 rounded-xl border px-4 py-3 text-sm',
              gmailNotice.type === 'success'
                ? 'border-emerald-200 bg-emerald-50 text-emerald-900'
                : 'border-rose-200 bg-rose-50 text-rose-900',
            )}
          >
            <div className="flex items-start gap-2.5">
              {gmailNotice.type === 'success' ? (
                <CheckCircle2
                  className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600"
                  aria-hidden="true"
                />
              ) : (
                <AlertCircle
                  className="mt-0.5 h-4 w-4 shrink-0 text-rose-600"
                  aria-hidden="true"
                />
              )}
              <span>{gmailNotice.message}</span>
            </div>
            <button
              type="button"
              onClick={() => setGmailNotice(null)}
              aria-label="Dismiss Gmail notification"
              className="inline-flex h-6 w-6 shrink-0 cursor-pointer items-center justify-center rounded-md text-current/70 hover:bg-black/5 hover:text-current"
            >
              <X className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          </div>
        )}
        {isLoading ? (
          <LoadingState />
        ) : (
          <>
            {activeTab === 'input' && (
              <RequestInputPanel
                value={requestText}
                onChange={onChangeRequestText}
                onAnalyse={onAnalyse}
                onAnalyseFromAudio={onAnalyseFromAudio}
                onClear={onClearRequest}
                isLoading={isLoading}
                error={error}
                onDismissError={onDismissError}
              />
            )}

            {activeTab === 'analysis' &&
              (analysis ? (
                <AnalysisDashboard
                  analysis={analysis}
                  emailDrafts={emailDrafts}
                  onOpenEmailComposer={() => setEmailModalOpen(true)}
                  onOpenQuestions={() => onSelectTab('questions')}
                />
              ) : (
                renderEmptyTab(
                  'No analysis loaded yet',
                  'Paste a client project request and click Analyse to inspect verified requirements, evidence quotes, vague terms, and scope risks.',
                  <LayoutDashboard className="h-5 w-5" aria-hidden="true" />,
                )
              ))}

            {activeTab === 'brief' &&
              (brief ? (
                <ProjectBriefEditor
                  brief={brief}
                  checklistItems={checklistItems}
                  onChange={onUpdateBrief}
                  onResetToOriginal={onResetBriefToOriginal}
                  hasUnsavedChanges={hasUnsavedBriefChanges}
                  lastSavedLabel={lastSavedLabel}
                />
              ) : (
                renderEmptyTab(
                  'No project brief ready to edit',
                  'Submit a client project request to generate an editable brief.',
                  <FileEdit className="h-5 w-5" aria-hidden="true" />,
                )
              ))}

            {activeTab === 'questions' &&
              (brief ? (
                <ClientQuestions
                  questions={brief.clientQuestions}
                  onChange={(clientQuestions) =>
                    onUpdateBrief((prev) => ({ ...prev, clientQuestions }))
                  }
                  title="Client clarification questions"
                  description="Filter by priority, edit wording inline, and copy individual questions or the entire list."
                />
              ) : (
                renderEmptyTab(
                  'No client questions yet',
                  'Submit a client project request to generate prioritized clarifying questions.',
                  <HelpCircle className="h-5 w-5" aria-hidden="true" />,
                )
              ))}

            {activeTab === 'checklist' &&
              (analysis ? (
                <ChecklistPanel
                  items={checklistItems}
                  completedCount={checklistCompletedCount}
                  onToggle={onToggleChecklist}
                  onUpdate={onUpdateChecklist}
                  onAdd={onAddChecklist}
                  onRemove={onRemoveChecklist}
                />
              ) : (
                renderEmptyTab(
                  'No pre-kickoff checklist loaded',
                  'Submit a client project request to generate a pre-kickoff checklist.',
                  <CheckSquare className="h-5 w-5" aria-hidden="true" />,
                )
              ))}

            {activeTab === 'report' && (
              <FinalReportPanel
                conversationId={conversationId ?? analysis?.conversationId}
              />
            )}
          </>
        )}
      </main>

      {analysis && (
        <EmailComposerModal
          isOpen={emailModalOpen}
          onClose={() => setEmailModalOpen(false)}
          conversationId={conversationId ?? analysis.conversationId}
          projectTitle={analysis.summary.projectTitle}
          existingDrafts={emailDrafts}
          onDraftsChanged={onEmailDraftsChanged}
        />
      )}
    </div>
  )
}
