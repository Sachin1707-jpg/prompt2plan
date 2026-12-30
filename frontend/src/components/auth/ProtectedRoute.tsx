import type { ReactNode } from 'react'
import { Loader2 } from 'lucide-react'
import { Navigate, useLocation } from 'react-router-dom'
import { useAuth } from '../../contexts/AuthContext'

interface ProtectedRouteProps {
  children: ReactNode
}

export function ProtectedRoute({ children }: ProtectedRouteProps) {
  const { user, isLoading, signedOutRedirect } = useAuth()
  const location = useLocation()

  if (isLoading) {
    return (
      <div
        role="status"
        aria-live="polite"
        className="flex min-h-screen items-center justify-center bg-slate-50 px-4"
      >
        <div className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white px-5 py-4 shadow-xs">
          <Loader2 className="h-5 w-5 animate-spin text-blue-600" aria-hidden="true" />
          <span className="text-sm font-medium text-slate-700">
            Checking your session…
          </span>
        </div>
      </div>
    )
  }

  if (!user) {
    return (
      <Navigate
        to={signedOutRedirect ? '/' : '/login'}
        state={signedOutRedirect ? undefined : { from: location.pathname }}
        replace
      />
    )
  }

  return <>{children}</>
}
