import type { ReactNode } from 'react'
import { Menu } from 'lucide-react'
import { Logo } from '../common/Logo'
import { Button } from '../common/Button'

interface HeaderProps {
  mode: 'landing' | 'workspace'
  workspaceTitle?: string
  onNavigateHome: () => void
  onLogin?: () => void
  onGetStarted?: () => void
  onStartAnalysing?: () => void
  onOpenMobileMenu?: () => void
  rightSlot?: ReactNode
}

export function Header({
  mode,
  workspaceTitle,
  onNavigateHome,
  onLogin,
  onGetStarted,
  onStartAnalysing,
  onOpenMobileMenu,
  rightSlot,
}: HeaderProps) {
  if (mode === 'landing') {
    const primaryAction = onGetStarted ?? onStartAnalysing
    return (
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur-sm">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
          <Logo onClick={onNavigateHome} />

          <nav className="hidden items-center gap-7 text-sm font-medium text-slate-600 md:flex">
            <a href="#workflow" className="transition-colors hover:text-slate-900">
              How it works
            </a>
            <a href="#features" className="transition-colors hover:text-slate-900">
              What you get
            </a>
            <a href="#preview" className="transition-colors hover:text-slate-900">
              Example output
            </a>
          </nav>

          <div className="flex items-center gap-2.5">
            {onLogin && (
              <Button variant="ghost" onClick={onLogin} size="md">
                Login
              </Button>
            )}
            {primaryAction && (
              <Button onClick={primaryAction} size="md">
                Get Started
              </Button>
            )}
          </div>
        </div>
      </header>
    )
  }

  return (
    <header className="sticky top-0 z-20 flex h-14 items-center justify-between gap-4 border-b border-slate-200 bg-white px-4 sm:px-6">
      <div className="flex min-w-0 items-center gap-3">
        {onOpenMobileMenu && (
          <button
            type="button"
            onClick={onOpenMobileMenu}
            className="inline-flex h-9 w-9 cursor-pointer items-center justify-center rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-50 hover:text-slate-900 lg:hidden"
            aria-label="Open workspace navigation"
          >
            <Menu className="h-4 w-4" aria-hidden="true" />
          </button>
        )}
        <h1 className="truncate text-sm font-semibold text-slate-900 sm:text-base">
          {workspaceTitle || 'Workspace'}
        </h1>
      </div>

      <div className="flex shrink-0 items-center gap-3">
        {rightSlot}
      </div>
    </header>
  )
}
