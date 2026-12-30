import {
  CheckSquare,
  FileEdit,
  FileInput,
  HelpCircle,
  LayoutDashboard,
  Plus,
  X,
} from 'lucide-react'
import type { ExampleRequest, WorkspaceTab } from '../../types/brief'
import { cn } from '../../utils/cn'
import { Button } from '../common/Button'
import { Logo } from '../common/Logo'

interface SidebarProps {
  activeTab: WorkspaceTab
  onSelectTab: (tab: WorkspaceTab) => void
  onNewAnalysis: () => void
  onNavigateHome: () => void
  examples: ExampleRequest[]
  onSelectExample: (example: ExampleRequest) => void
  hasAnalysis: boolean
  counts: {
    analysisIssues: number
    questions: number
    checklistRemaining: number
  }
  mobileOpen: boolean
  onCloseMobile: () => void
}

const navItems: Array<{
  id: WorkspaceTab
  label: string
  icon: typeof FileInput
}> = [
  { id: 'input', label: 'Request input', icon: FileInput },
  { id: 'analysis', label: 'Analysis dashboard', icon: LayoutDashboard },
  { id: 'brief', label: 'Project brief', icon: FileEdit },
  { id: 'questions', label: 'Client questions', icon: HelpCircle },
  { id: 'checklist', label: 'Checklist', icon: CheckSquare },
]

export function Sidebar({
  activeTab,
  onSelectTab,
  onNewAnalysis,
  onNavigateHome,
  examples,
  onSelectExample,
  hasAnalysis,
  counts,
  mobileOpen,
  onCloseMobile,
}: SidebarProps) {
  const getCount = (tabId: WorkspaceTab): number | null => {
    if (!hasAnalysis) return null
    if (tabId === 'analysis' && counts.analysisIssues > 0) return counts.analysisIssues
    if (tabId === 'questions' && counts.questions > 0) return counts.questions
    if (tabId === 'checklist' && counts.checklistRemaining > 0) return counts.checklistRemaining
    return null
  }

  const renderSidebarBody = (isMobile: boolean) => (
    <div className="flex h-full flex-col bg-slate-50/80">
      <div className="flex h-14 items-center justify-between border-b border-slate-200 bg-white px-4">
        <Logo onClick={onNavigateHome} />
        {isMobile && (
          <button
            type="button"
            onClick={onCloseMobile}
            className="inline-flex h-8 w-8 cursor-pointer items-center justify-center rounded-lg text-slate-500 hover:bg-slate-100 hover:text-slate-900"
            aria-label="Close sidebar"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        )}
      </div>

      <div className="p-3">
        <Button
          className="w-full justify-center"
          onClick={() => {
            onNewAnalysis()
            onCloseMobile()
          }}
        >
          <Plus className="h-4 w-4" aria-hidden="true" />
          New analysis
        </Button>
      </div>

      <nav className="space-y-0.5 px-3" aria-label="Workspace sections">
        <p className="px-2.5 pb-1.5 pt-1 text-[11px] font-semibold tracking-wider text-slate-500 uppercase">
          Workspace
        </p>
        {navItems.map((item) => {
          const Icon = item.icon
          const isActive = activeTab === item.id
          const badgeCount = getCount(item.id)
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => {
                onSelectTab(item.id)
                onCloseMobile()
              }}
              aria-current={isActive ? 'page' : undefined}
              className={cn(
                'flex w-full cursor-pointer items-center justify-between rounded-lg px-2.5 py-2 text-left text-sm font-medium transition-colors',
                isActive
                  ? 'bg-blue-50 text-blue-700'
                  : 'text-slate-700 hover:bg-slate-200/60 hover:text-slate-900',
              )}
            >
              <span className="flex items-center gap-2.5 truncate">
                <Icon
                  className={cn(
                    'h-4 w-4 shrink-0',
                    isActive ? 'text-blue-600' : 'text-slate-500',
                  )}
                  aria-hidden="true"
                />
                <span className="truncate">{item.label}</span>
              </span>
              {badgeCount !== null && (
                <span
                  className={cn(
                    'ml-2 rounded-full px-1.5 py-0.5 text-[11px] font-semibold tabular-nums',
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

      <div className="mt-6 flex-1 overflow-y-auto px-3 pb-4">
        <p className="px-2.5 pb-1.5 text-[11px] font-semibold tracking-wider text-slate-500 uppercase">
          Example prompts
        </p>
        <div className="space-y-1">
          {examples.map((sample) => (
            <button
              key={sample.id}
              type="button"
              onClick={() => {
                onSelectExample(sample)
                onCloseMobile()
              }}
              className="w-full cursor-pointer rounded-lg border border-transparent px-2.5 py-2 text-left transition-colors hover:border-slate-200 hover:bg-white"
            >
              <p className="truncate text-xs font-semibold text-slate-900">
                {sample.title}
              </p>
              <p className="mt-0.5 truncate text-[11px] text-slate-500">
                {sample.clientName} · {sample.category}
              </p>
            </button>
          ))}
        </div>
      </div>

      <div className="border-t border-slate-200 bg-white px-4 py-3">
        <p className="text-xs font-medium text-slate-700">Live API connected</p>
        <p className="mt-0.5 text-[11px] leading-snug text-slate-500">
          Verified via FastAPI backend.
        </p>
      </div>
    </div>
  )

  return (
    <>
      <aside className="hidden w-64 shrink-0 border-r border-slate-200 lg:block">
        <div className="sticky top-0 h-screen">{renderSidebarBody(false)}</div>
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-40 flex lg:hidden">
          <div
            className="fixed inset-0 bg-slate-900/40"
            onClick={onCloseMobile}
            aria-hidden="true"
          />
          <aside className="relative z-50 w-72 max-w-[85vw] border-r border-slate-200 bg-white shadow-lg">
            {renderSidebarBody(true)}
          </aside>
        </div>
      )}
    </>
  )
}
