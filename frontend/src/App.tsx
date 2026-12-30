import { useCallback, useEffect, useState, type ReactNode } from 'react'
import {
  BrowserRouter,
  Navigate,
  Route,
  Routes,
  useNavigate,
} from 'react-router-dom'
import { ProtectedRoute } from './components/auth/ProtectedRoute'
import { PublicOnlyRoute } from './components/auth/PublicOnlyRoute'
import { DashboardLayout } from './components/layout/DashboardLayout'
import { AuthProvider, useAuth } from './contexts/AuthContext'
import { useAnalysis } from './hooks/useAnalysis'
import { useChecklist } from './hooks/useChecklist'
import { AuthPage } from './pages/AuthPage'
import { LandingPage } from './pages/LandingPage'
import { UserDashboard } from './pages/UserDashboard'
import { WorkspacePage } from './pages/WorkspacePage'
import {
  deleteConversation,
  listConversations,
  renameConversation,
  type ConversationSummary,
} from './services/conversationApi'
import {
  listConversationEmailDrafts,
  type EmailDraft,
} from './services/emailApi'
import type { AudioProvenancePayload } from './services/audioApi'
import type { WorkspaceTab } from './types/brief'

function AppRoutes() {
  const navigate = useNavigate()
  const { user } = useAuth()
  const [activeTab, setActiveTab] = useState<WorkspaceTab>('input')
  const [conversations, setConversations] = useState<ConversationSummary[]>([])
  const [isLoadingConversations, setIsLoadingConversations] = useState(false)
  const [conversationsError, setConversationsError] = useState<string | null>(
    null,
  )
  const [emailDrafts, setEmailDrafts] = useState<EmailDraft[]>([])

  const {
    requestText,
    setRequestText,
    conversationId,
    analysis,
    brief,
    isLoading,
    error,
    hasUnsavedBriefChanges,
    lastSavedLabel,
    runAnalysis,
    loadAnalysis,
    updateBrief,
    resetBriefToOriginal,
    resetWorkspace,
    clearError,
  } = useAnalysis()

  const {
    items: checklistItems,
    completedCount: checklistCompletedCount,
    replaceItems: replaceChecklistItems,
    toggleItem: toggleChecklistItem,
    updateItem: updateChecklistItem,
    addItem: addChecklistItem,
    removeItem: removeChecklistItem,
  } = useChecklist()

  const refreshConversations = useCallback(async () => {
    if (!user) return
    setIsLoadingConversations(true)
    setConversationsError(null)
    try {
      const items = await listConversations()
      setConversations(items)
    } catch (err) {
      setConversationsError(
        err instanceof Error
          ? err.message
          : 'Unable to load saved conversations.',
      )
    } finally {
      setIsLoadingConversations(false)
    }
  }, [user])

  const loadDraftsForConversation = useCallback(async (targetId: string) => {
    try {
      const drafts = await listConversationEmailDrafts(targetId)
      setEmailDrafts(drafts)
    } catch {
      setEmailDrafts([])
    }
  }, [])

  useEffect(() => {
    if (user) {
      void refreshConversations()
    } else {
      setConversations([])
      setConversationsError(null)
      setEmailDrafts([])
      resetWorkspace()
      replaceChecklistItems([])
    }
  }, [user, refreshConversations, resetWorkspace, replaceChecklistItems])

  const handleNewAnalysis = useCallback(() => {
    resetWorkspace()
    replaceChecklistItems([])
    setEmailDrafts([])
    setActiveTab('input')
    navigate('/dashboard/new')
  }, [resetWorkspace, replaceChecklistItems, navigate])

  const handleAnalyse = useCallback(async () => {
    const result = await runAnalysis(requestText, conversationId)
    if (result) {
      replaceChecklistItems(result.checklist)
      setActiveTab('analysis')
      window.scrollTo({ top: 0 })
      void refreshConversations()
      if (result.conversationId) {
        void loadDraftsForConversation(result.conversationId)
      } else {
        setEmailDrafts([])
      }
    }
  }, [
    runAnalysis,
    requestText,
    conversationId,
    replaceChecklistItems,
    refreshConversations,
    loadDraftsForConversation,
  ])

  const handleAnalyseFromAudio = useCallback(
    async (
      approvedProjectRequest: string,
      provenance: AudioProvenancePayload,
    ) => {
      setRequestText(approvedProjectRequest)
      const result = await runAnalysis(approvedProjectRequest, conversationId, {
        inputSource: 'audio',
        audioMetadata: provenance,
      })
      if (result) {
        replaceChecklistItems(result.checklist)
        setActiveTab('analysis')
        window.scrollTo({ top: 0 })
        void refreshConversations()
        if (result.conversationId) {
          void loadDraftsForConversation(result.conversationId)
        } else {
          setEmailDrafts([])
        }
      }
    },
    [
      setRequestText,
      runAnalysis,
      conversationId,
      replaceChecklistItems,
      refreshConversations,
      loadDraftsForConversation,
    ],
  )

  const handleOpenConversation = useCallback(
    (conv: ConversationSummary) => {
      if (conv.latestAnalysis) {
        loadAnalysis({
          ...conv.latestAnalysis,
          conversationId: conv.id,
          conversationTitle: conv.title,
        })
        replaceChecklistItems(conv.latestAnalysis.checklist)
        void loadDraftsForConversation(conv.id)
        setActiveTab('analysis')
      } else {
        resetWorkspace()
        replaceChecklistItems([])
        setEmailDrafts([])
        setActiveTab('input')
      }
      navigate('/dashboard/new')
      window.scrollTo({ top: 0 })
    },
    [
      loadAnalysis,
      resetWorkspace,
      replaceChecklistItems,
      loadDraftsForConversation,
      navigate,
    ],
  )

  const handleRenameConversation = useCallback(
    async (id: string, title: string) => {
      setConversationsError(null)
      const updated = await renameConversation(id, title)
      setConversations((prev) =>
        prev.map((item) => (item.id === id ? updated : item)),
      )
    },
    [],
  )

  const handleDeleteConversation = useCallback(
    async (id: string) => {
      setConversationsError(null)
      await deleteConversation(id)
      setConversations((prev) => prev.filter((item) => item.id !== id))
      if (conversationId === id) {
        resetWorkspace()
        replaceChecklistItems([])
        setEmailDrafts([])
      }
    },
    [conversationId, resetWorkspace, replaceChecklistItems],
  )

  const renderProtectedDashboard = (content: ReactNode) => (
    <ProtectedRoute>
      <DashboardLayout briefsCount={conversations.length}>
        {content}
      </DashboardLayout>
    </ProtectedRoute>
  )

  return (
    <Routes>
      <Route
        path="/"
        element={
          <LandingPage
            onLogin={() => navigate('/login')}
            onGetStarted={() => navigate('/signup')}
            onOpenSample={() => navigate('/login')}
          />
        }
      />

      <Route
        path="/login"
        element={
          <PublicOnlyRoute>
            <AuthPage mode="login" />
          </PublicOnlyRoute>
        }
      />

      <Route
        path="/signup"
        element={
          <PublicOnlyRoute>
            <AuthPage mode="signup" />
          </PublicOnlyRoute>
        }
      />

      <Route
        path="/dashboard"
        element={renderProtectedDashboard(
          <UserDashboard
            section="overview"
            conversations={conversations}
            isLoadingConversations={isLoadingConversations}
            conversationsError={conversationsError}
            onOpenConversation={handleOpenConversation}
            onRenameConversation={handleRenameConversation}
            onDeleteConversation={handleDeleteConversation}
            onStartNewAnalysis={handleNewAnalysis}
          />,
        )}
      />

      <Route
        path="/dashboard/new"
        element={renderProtectedDashboard(
          <WorkspacePage
            activeTab={activeTab}
            onSelectTab={setActiveTab}
            onNewAnalysis={handleNewAnalysis}
            requestText={requestText}
            onChangeRequestText={setRequestText}
            onAnalyse={() => void handleAnalyse()}
            onAnalyseFromAudio={(text, provenance) =>
              void handleAnalyseFromAudio(text, provenance)
            }
            onClearRequest={() => {
              clearError()
              setRequestText('')
            }}
            analysis={analysis}
            conversationId={conversationId}
            emailDrafts={emailDrafts}
            onEmailDraftsChanged={setEmailDrafts}
            brief={brief}
            onUpdateBrief={updateBrief}
            onResetBriefToOriginal={resetBriefToOriginal}
            hasUnsavedBriefChanges={hasUnsavedBriefChanges}
            lastSavedLabel={lastSavedLabel}
            isLoading={isLoading}
            error={error}
            onDismissError={clearError}
            checklistItems={checklistItems}
            checklistCompletedCount={checklistCompletedCount}
            onToggleChecklist={toggleChecklistItem}
            onUpdateChecklist={updateChecklistItem}
            onAddChecklist={addChecklistItem}
            onRemoveChecklist={removeChecklistItem}
          />,
        )}
      />

      <Route
        path="/dashboard/briefs"
        element={renderProtectedDashboard(
          <UserDashboard
            section="briefs"
            conversations={conversations}
            isLoadingConversations={isLoadingConversations}
            conversationsError={conversationsError}
            onOpenConversation={handleOpenConversation}
            onRenameConversation={handleRenameConversation}
            onDeleteConversation={handleDeleteConversation}
            onStartNewAnalysis={handleNewAnalysis}
          />,
        )}
      />

      <Route
        path="/dashboard/settings"
        element={renderProtectedDashboard(
          <UserDashboard
            section="settings"
            conversations={conversations}
            isLoadingConversations={isLoadingConversations}
            conversationsError={conversationsError}
            onOpenConversation={handleOpenConversation}
            onRenameConversation={handleRenameConversation}
            onDeleteConversation={handleDeleteConversation}
            onStartNewAnalysis={handleNewAnalysis}
          />,
        )}
      />

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

export function AppContent() {
  return (
    <AuthProvider>
      <AppRoutes />
    </AuthProvider>
  )
}

function App() {
  return (
    <BrowserRouter>
      <AppContent />
    </BrowserRouter>
  )
}

export default App
