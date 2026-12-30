import { useState, type ReactNode } from 'react'
import {
  FileText,
  LayoutDashboard,
  LogOut,
  Menu,
  Plus,
  Settings,
  X,
} from 'lucide-react'
import { NavLink, useNavigate } from 'react-router-dom'
import { useAuth } from '../../contexts/AuthContext'
import { cn } from '../../utils/cn'
import { Logo } from '../common/Logo'

interface DashboardLayoutProps {
  children: ReactNode
  briefsCount: number
}

const navItems = [
  { to: '/dashboard', label: 'Overview', icon: LayoutDashboard, end: true },
  { to: '/dashboard/new', label: 'New Project Analysis', icon: Plus, end: false },
  { to: '/dashboard/briefs', label: 'My Briefs', icon: FileText, end: false },
  { to: '/dashboard/settings', label: 'Settings', icon: Settings, end: false },
]

function UserAvatar({
  name,
  photoURL,
}: {
  name: string
  photoURL: string | null
}) {
  const [imageFailed, setImageFailed] = useState(false)
  const initials = name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? '')
    .join('') || 'U'

  if (photoURL && !imageFailed) {
    return (
      <img
        src={photoURL}
        alt={name}
        onError={() => setImageFailed(true)}
        className="h-9 w-9 shrink-0 rounded-full border border-slate-200 object-cover"
      />
    )
  }

  return (
    <div
      aria-hidden="true"
      className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-blue-200 bg-blue-50 text-xs font-semibold text-blue-700"
    >
      {initials}
    </div>
  )
}

export function DashboardLayout({
  children,
  briefsCount,
}: DashboardLayoutProps) {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)
  const [isLoggingOut, setIsLoggingOut] = useState(false)

  const handleLogout = async () => {
    setIsLoggingOut(true)
    try {
      await logout()
    } finally {
      setIsLoggingOut(false)
    }
  }

  const displayName = user?.displayName || 'User'
  const email = user?.email || ''

  const renderSidebarBody = (isMobile: boolean) => (
    <div className="flex h-full flex-col bg-slate-50/80">
      <div className="flex h-16 items-center justify-between border-b border-slate-200 bg-white px-4">
        <Logo onClick={() => navigate('/dashboard')} />
        {isMobile && (
          <button
            type="button"
            onClick={() => setMobileMenuOpen(false)}
            className="inline-flex h-8 w-8 cursor-pointer items-center justify-center rounded-lg text-slate-500 hover:bg-slate-100 hover:text-slate-900"
            aria-label="Close dashboard menu"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        )}
      </div>

      <nav className="flex-1 space-y-1 p-3" aria-label="Dashboard navigation">
        <p className="px-2.5 pb-1.5 pt-2 text-[11px] font-semibold tracking-wider text-slate-500 uppercase">
          Menu
        </p>
        {navItems.map((item) => {
          const Icon = item.icon
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              onClick={() => setMobileMenuOpen(false)}
              className={({ isActive }) =>
                cn(
                  'flex w-full items-center justify-between rounded-lg px-2.5 py-2 text-sm font-medium transition-colors',
                  isActive
                    ? 'bg-blue-50 text-blue-700'
                    : 'text-slate-700 hover:bg-slate-200/60 hover:text-slate-900',
                )
              }
            >
              {({ isActive }) => (
                <>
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
                  {item.to === '/dashboard/briefs' && briefsCount > 0 && (
                    <span
                      className={cn(
                        'ml-2 rounded-full px-1.5 py-0.5 text-[11px] font-semibold tabular-nums',
                        isActive
                          ? 'bg-blue-100 text-blue-700'
                          : 'bg-slate-200/80 text-slate-700',
                      )}
                    >
                      {briefsCount}
                    </span>
                  )}
                </>
              )}
            </NavLink>
          )
        })}
      </nav>

      <div className="border-t border-slate-200 bg-white p-3">
        <button
          type="button"
          onClick={() => void handleLogout()}
          disabled={isLoggingOut}
          className="flex w-full cursor-pointer items-center gap-2.5 rounded-lg px-2.5 py-2 text-sm font-medium text-slate-700 transition-colors hover:bg-rose-50 hover:text-rose-700 disabled:cursor-not-allowed disabled:opacity-60"
        >
          <LogOut className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{isLoggingOut ? 'Logging out…' : 'Logout'}</span>
        </button>
      </div>
    </div>
  )

  return (
    <div className="flex min-h-screen bg-slate-50/40 text-slate-900">
      <aside className="hidden w-64 shrink-0 border-r border-slate-200 lg:block">
        <div className="sticky top-0 h-screen">{renderSidebarBody(false)}</div>
      </aside>

      {mobileMenuOpen && (
        <div className="fixed inset-0 z-40 flex lg:hidden">
          <div
            className="fixed inset-0 bg-slate-900/40"
            onClick={() => setMobileMenuOpen(false)}
            aria-hidden="true"
          />
          <aside className="relative z-50 w-72 max-w-[85vw] border-r border-slate-200 bg-white shadow-lg">
            {renderSidebarBody(true)}
          </aside>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between gap-4 border-b border-slate-200 bg-white px-4 sm:px-6">
          <div className="flex min-w-0 items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileMenuOpen(true)}
              className="inline-flex h-9 w-9 cursor-pointer items-center justify-center rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-50 hover:text-slate-900 lg:hidden"
              aria-label="Open dashboard menu"
            >
              <Menu className="h-4 w-4" aria-hidden="true" />
            </button>
            <p className="truncate text-sm font-semibold text-slate-900 sm:text-base">
              Welcome, {displayName}
            </p>
          </div>

          <div className="flex shrink-0 items-center gap-3">
            <div className="hidden text-right sm:block">
              <p className="text-xs font-semibold text-slate-900">
                {displayName}
              </p>
              <p className="text-[11px] text-slate-500">{email}</p>
            </div>
            <UserAvatar
              name={displayName}
              photoURL={user?.photoURL ?? null}
            />
          </div>
        </header>

        <div className="flex-1">{children}</div>
      </div>
    </div>
  )
}
