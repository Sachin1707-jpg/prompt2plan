import { useState, type FormEvent } from 'react'
import {
  AlertCircle,
  ArrowRight,
  Check,
  CheckCircle2,
  FileText,
  HelpCircle,
  Loader2,
  LogOut,
  Pencil,
  Plus,
  ShieldCheck,
  Trash2,
  X,
} from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { Badge } from '../components/common/Badge'
import { Button } from '../components/common/Button'
import { Card } from '../components/common/Card'
import { EmptyState } from '../components/common/EmptyState'
import { SummaryStatCard } from '../components/dashboard/SummaryStatCard'
import { useAuth } from '../contexts/AuthContext'
import type { ConversationSummary } from '../services/conversationApi'

interface UserDashboardProps {
  section: 'overview' | 'briefs' | 'settings'
  conversations: ConversationSummary[]
  isLoadingConversations: boolean
  conversationsError: string | null
  onOpenConversation: (conversation: ConversationSummary) => void
  onRenameConversation: (id: string, title: string) => Promise<void>
  onDeleteConversation: (id: string) => Promise<void>
  onStartNewAnalysis: () => void
}

export function UserDashboard({
  section,
  conversations,
  isLoadingConversations,
  conversationsError,
  onOpenConversation,
  onRenameConversation,
  onDeleteConversation,
  onStartNewAnalysis,
}: UserDashboardProps) {
  const { user, sendPasswordReset, logout } = useAuth()
  const navigate = useNavigate()
  const [resetMessage, setResetMessage] = useState<string | null>(null)
  const [resetError, setResetError] = useState<string | null>(null)
  const [isSendingReset, setIsSendingReset] = useState(false)

  const [editingId, setEditingId] = useState<string | null>(null)
  const [editingTitle, setEditingTitle] = useState('')
  const [actionBusyId, setActionBusyId] = useState<string | null>(null)

  const analysedBriefs = conversations
    .map((c) => c.latestAnalysis)
    .filter((item): item is NonNullable<typeof item> => item !== null)

  const totalBriefs = analysedBriefs.length
  const pendingRequirements = analysedBriefs.reduce(
    (sum, item) =>
      sum + item.completeness.unclearCount + item.completeness.missingCount,
    0,
  )
  const pendingQuestions = analysedBriefs.reduce(
    (sum, item) => sum + item.brief.clientQuestions.length,
    0,
  )

  const handlePasswordReset = async () => {
    if (!user?.email) return
    setResetMessage(null)
    setResetError(null)
    setIsSendingReset(true)
    try {
      await sendPasswordReset(user.email)
      setResetMessage(`Password reset instructions sent to ${user.email}.`)
    } catch (err) {
      setResetError(
        err instanceof Error
          ? err.message
          : 'Unable to send password reset email.',
      )
    } finally {
      setIsSendingReset(false)
    }
  }

  const handleSignOut = async () => {
    await logout()
  }

  const startRename = (conversation: ConversationSummary) => {
    setEditingId(conversation.id)
    setEditingTitle(conversation.title)
  }

  const submitRename = async (e: FormEvent, id: string) => {
    e.preventDefault()
    const trimmed = editingTitle.trim()
    if (!trimmed) return
    setActionBusyId(id)
    try {
      await onRenameConversation(id, trimmed)
      setEditingId(null)
    } finally {
      setActionBusyId(null)
    }
  }

  const handleDelete = async (id: string) => {
    setActionBusyId(id)
    try {
      await onDeleteConversation(id)
    } finally {
      setActionBusyId(null)
    }
  }

  const renderConversationCard = (conv: ConversationSummary) => {
    const analysis = conv.latestAnalysis
    const isEditing = editingId === conv.id
    const isBusy = actionBusyId === conv.id

    return (
      <Card
        key={conv.id}
        padding="md"
        className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between"
      >
        <div className="min-w-0 flex-1 space-y-1">
          {isEditing ? (
            <form
              onSubmit={(e) => void submitRename(e, conv.id)}
              className="flex flex-wrap items-center gap-2"
            >
              <input
                type="text"
                value={editingTitle}
                onChange={(e) => setEditingTitle(e.target.value)}
                aria-label="Rename conversation"
                className="h-8 min-w-[200px] flex-1 rounded-lg border border-slate-300 bg-white px-2.5 text-sm text-slate-900 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20"
              />
              <Button type="submit" size="sm" disabled={isBusy || !editingTitle.trim()}>
                <Check className="h-3.5 w-3.5" aria-hidden="true" />
                Save
              </Button>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={() => setEditingId(null)}
                disabled={isBusy}
              >
                <X className="h-3.5 w-3.5" aria-hidden="true" />
                Cancel
              </Button>
            </form>
          ) : (
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="truncate text-sm font-semibold text-slate-900">
                {conv.title}
              </h3>
              {analysis && (
                <>
                  <Badge variant="blue">{analysis.summary.projectType}</Badge>
                  <Badge
                    variant={
                      analysis.completeness.level === 'high'
                        ? 'success'
                        : analysis.completeness.level === 'medium'
                          ? 'warning'
                          : 'danger'
                    }
                  >
                    {analysis.completeness.score}/100
                  </Badge>
                </>
              )}
            </div>
          )}

          <p className="line-clamp-2 text-xs text-slate-600">
            {analysis
              ? analysis.summary.summary
              : conv.lastMessagePreview || 'No messages yet.'}
          </p>
          <p className="text-[11px] text-slate-500">
            {conv.messageCount} message(s)
            {analysis
              ? ` · ${
                  analysis.completeness.unclearCount +
                  analysis.completeness.missingCount
                } pending requirement(s) · ${
                  analysis.brief.clientQuestions.length
                } question(s)`
              : ''}
          </p>
        </div>

        <div className="flex shrink-0 items-center gap-1.5">
          {!isEditing && (
            <button
              type="button"
              onClick={() => startRename(conv)}
              disabled={isBusy}
              aria-label={`Rename ${conv.title}`}
              className="inline-flex h-8 w-8 cursor-pointer items-center justify-center rounded-lg border border-transparent text-slate-400 hover:border-slate-200 hover:bg-slate-50 hover:text-slate-700 disabled:opacity-50"
            >
              <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          )}
          <button
            type="button"
            onClick={() => void handleDelete(conv.id)}
            disabled={isBusy}
            aria-label={`Delete ${conv.title}`}
            className="inline-flex h-8 w-8 cursor-pointer items-center justify-center rounded-lg border border-transparent text-slate-400 hover:border-rose-200 hover:bg-rose-50 hover:text-rose-600 disabled:opacity-50"
          >
            {isBusy ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
            ) : (
              <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
            )}
          </button>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => onOpenConversation(conv)}
            disabled={isBusy}
          >
            Open
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Button>
        </div>
      </Card>
    )
  }

  if (section === 'settings') {
    const isGoogleUser = user?.providerId === 'google.com'
    return (
      <main className="mx-auto w-full max-w-4xl space-y-6 px-4 py-6 sm:px-6 lg:px-8">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-900">
            Account settings
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Manage your authenticated account details and session.
          </p>
        </div>

        <Card padding="lg" className="space-y-5">
          <div className="flex items-center gap-3 border-b border-slate-100 pb-4">
            <ShieldCheck className="h-5 w-5 text-blue-600" aria-hidden="true" />
            <div>
              <h2 className="text-base font-semibold text-slate-900">
                Profile &amp; sign-in method
              </h2>
              <p className="text-xs text-slate-500">
                Managed securely through Firebase Authentication.
              </p>
            </div>
          </div>

          <dl className="grid gap-4 sm:grid-cols-2">
            <div>
              <dt className="text-xs font-medium text-slate-500">Name</dt>
              <dd className="mt-1 text-sm font-medium text-slate-900">
                {user?.displayName || '—'}
              </dd>
            </div>
            <div>
              <dt className="text-xs font-medium text-slate-500">Email</dt>
              <dd className="mt-1 text-sm font-medium text-slate-900">
                {user?.email || '—'}
              </dd>
            </div>
            <div>
              <dt className="text-xs font-medium text-slate-500">
                Authentication provider
              </dt>
              <dd className="mt-1">
                <Badge variant="blue">
                  {isGoogleUser ? 'Google OAuth' : 'Email & Password'}
                </Badge>
              </dd>
            </div>
            <div>
              <dt className="text-xs font-medium text-slate-500">
                Email verification
              </dt>
              <dd className="mt-1">
                <Badge variant={user?.emailVerified ? 'success' : 'warning'}>
                  {user?.emailVerified ? 'Verified' : 'Not verified'}
                </Badge>
              </dd>
            </div>
          </dl>

          {resetMessage && (
            <div
              role="status"
              className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-xs text-emerald-800"
            >
              <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{resetMessage}</span>
            </div>
          )}

          {resetError && (
            <div
              role="alert"
              className="flex items-center gap-2 rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-800"
            >
              <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{resetError}</span>
            </div>
          )}

          <div className="flex flex-wrap gap-3 border-t border-slate-100 pt-4">
            {!isGoogleUser && (
              <Button
                variant="secondary"
                onClick={() => void handlePasswordReset()}
                disabled={isSendingReset}
              >
                {isSendingReset
                  ? 'Sending reset link…'
                  : 'Send password reset email'}
              </Button>
            )}
            <Button variant="danger" onClick={() => void handleSignOut()}>
              <LogOut className="h-4 w-4" aria-hidden="true" />
              Logout
            </Button>
          </div>
        </Card>
      </main>
    )
  }

  if (section === 'briefs') {
    return (
      <main className="mx-auto w-full max-w-5xl space-y-6 px-4 py-6 sm:px-6 lg:px-8">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-xl font-semibold tracking-tight text-slate-900">
              My Briefs
            </h1>
            <p className="mt-1 text-sm text-slate-600">
              Your saved project conversations and verified briefs stored in Supabase PostgreSQL.
            </p>
          </div>
          <Button onClick={onStartNewAnalysis}>
            <Plus className="h-4 w-4" aria-hidden="true" />
            New Project Analysis
          </Button>
        </div>

        {conversationsError && (
          <div
            role="alert"
            className="flex items-center gap-2 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800"
          >
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{conversationsError}</span>
          </div>
        )}

        {isLoadingConversations ? (
          <div className="flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-5 py-8 text-sm text-slate-600">
            <Loader2 className="h-4 w-4 animate-spin text-blue-600" aria-hidden="true" />
            <span>Loading your saved briefs…</span>
          </div>
        ) : conversations.length === 0 ? (
          <EmptyState
            title="No project briefs yet"
            description="You haven't analysed any client requests yet. Start a new analysis to save your first verified brief to your account."
            icon={<FileText className="h-5 w-5" aria-hidden="true" />}
            action={
              <Button onClick={onStartNewAnalysis}>
                <Plus className="h-4 w-4" aria-hidden="true" />
                Start your first analysis
              </Button>
            }
          />
        ) : (
          <div className="space-y-3">
            {conversations.map(renderConversationCard)}
          </div>
        )}
      </main>
    )
  }

  // Overview section
  return (
    <main className="mx-auto w-full max-w-5xl space-y-6 px-4 py-6 sm:px-6 lg:px-8">
      <Card padding="lg">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-xl font-semibold tracking-tight text-slate-900 sm:text-2xl">
              Welcome back, {user?.displayName || 'there'}
            </h1>
            <p className="mt-1 max-w-2xl text-sm text-slate-600">
              Turn raw client requests into evidence-verified requirements, scope risks, and editable project briefs.
            </p>
          </div>
          <Button size="lg" onClick={onStartNewAnalysis} className="shrink-0">
            <Plus className="h-4 w-4" aria-hidden="true" />
            New Project Analysis
          </Button>
        </div>
      </Card>

      {conversationsError && (
        <div
          role="alert"
          className="flex items-center gap-2 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800"
        >
          <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{conversationsError}</span>
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-3">
        <SummaryStatCard
          label="Total briefs analysed"
          value={totalBriefs}
          helperText={
            totalBriefs === 0
              ? 'No analyses saved yet'
              : 'Persisted in your account'
          }
          tone="blue"
          icon={<FileText className="h-4 w-4" aria-hidden="true" />}
        />
        <SummaryStatCard
          label="Pending requirements"
          value={pendingRequirements}
          helperText="Unclear or missing items awaiting clarity"
          tone="warning"
          icon={<AlertCircle className="h-4 w-4" aria-hidden="true" />}
        />
        <SummaryStatCard
          label="Client questions"
          value={pendingQuestions}
          helperText="Questions ready to share with clients"
          tone="neutral"
          icon={<HelpCircle className="h-4 w-4" aria-hidden="true" />}
        />
      </div>

      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-semibold text-slate-900">
            Recent project briefs
          </h2>
          {conversations.length > 0 && (
            <button
              type="button"
              onClick={() => navigate('/dashboard/briefs')}
              className="cursor-pointer text-xs font-medium text-blue-600 hover:text-blue-700"
            >
              View all
            </button>
          )}
        </div>

        {isLoadingConversations ? (
          <div className="flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-5 py-8 text-sm text-slate-600">
            <Loader2 className="h-4 w-4 animate-spin text-blue-600" aria-hidden="true" />
            <span>Loading recent briefs…</span>
          </div>
        ) : conversations.length === 0 ? (
          <EmptyState
            title="No recent briefs to show"
            description="Once you analyse a client project request, your saved brief summary, pending requirements, and client questions will appear here. No sample records are shown."
            icon={<FileText className="h-5 w-5" aria-hidden="true" />}
            action={
              <Button onClick={onStartNewAnalysis}>
                <Plus className="h-4 w-4" aria-hidden="true" />
                New Project Analysis
              </Button>
            }
          />
        ) : (
          <div className="space-y-3">
            {conversations.slice(0, 3).map(renderConversationCard)}
          </div>
        )}
      </section>
    </main>
  )
}
