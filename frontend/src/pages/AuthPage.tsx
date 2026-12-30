import { useEffect, useState } from 'react'
import { AlertCircle, ArrowLeft, CheckCircle2, Info } from 'lucide-react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { GoogleAuthButton } from '../components/auth/GoogleAuthButton'
import { LoginForm } from '../components/auth/LoginForm'
import { SignupForm } from '../components/auth/SignupForm'
import { Logo } from '../components/common/Logo'
import { useAuth } from '../contexts/AuthContext'

interface AuthPageProps {
  mode: 'login' | 'signup'
}

export function AuthPage({ mode }: AuthPageProps) {
  const navigate = useNavigate()
  const location = useLocation()
  const {
    isConfigured,
    authError,
    clearAuthError,
    signInWithGoogle,
    signInWithEmail,
    signUpWithEmail,
    sendPasswordReset,
  } = useAuth()

  const [isEmailSubmitting, setIsEmailSubmitting] = useState(false)
  const [isGoogleSubmitting, setIsGoogleSubmitting] = useState(false)
  const [successMessage, setSuccessMessage] = useState<string | null>(null)

  const redirectTo =
    (location.state as { from?: string } | null)?.from || '/dashboard'

  useEffect(() => {
    clearAuthError()
    setSuccessMessage(null)
  }, [mode, clearAuthError])

  const handleGoogleAuth = async () => {
    setSuccessMessage(null)
    setIsGoogleSubmitting(true)
    try {
      await signInWithGoogle()
      navigate(redirectTo, { replace: true })
    } catch {
      // AuthContext stores the user-friendly error message.
    } finally {
      setIsGoogleSubmitting(false)
    }
  }

  const handleLogin = async (email: string, password: string) => {
    setSuccessMessage(null)
    setIsEmailSubmitting(true)
    try {
      await signInWithEmail(email, password)
      navigate(redirectTo, { replace: true })
    } catch {
      // Error surfaced via authError.
    } finally {
      setIsEmailSubmitting(false)
    }
  }

  const handleSignup = async (
    fullName: string,
    email: string,
    password: string,
  ) => {
    setSuccessMessage(null)
    setIsEmailSubmitting(true)
    try {
      await signUpWithEmail(fullName, email, password)
      navigate('/dashboard', { replace: true })
    } catch {
      // Error surfaced via authError.
    } finally {
      setIsEmailSubmitting(false)
    }
  }

  const handleForgotPassword = async (email: string) => {
    setSuccessMessage(null)
    try {
      await sendPasswordReset(email)
      setSuccessMessage(
        `Password reset link sent to ${email}. Check your inbox.`,
      )
    } catch {
      // Error surfaced via authError.
    }
  }

  const isBusy = isEmailSubmitting || isGoogleSubmitting
  const isLogin = mode === 'login'

  return (
    <div className="flex min-h-screen flex-col bg-slate-50/70 text-slate-900">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <Logo onClick={() => navigate('/')} />
          <Link
            to="/"
            className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 transition-colors hover:text-slate-900"
          >
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            Back to home
          </Link>
        </div>
      </header>

      <main className="flex flex-1 items-center justify-center px-4 py-12 sm:px-6">
        <div className="w-full max-w-md space-y-5">
          {!isConfigured && (
            <div
              role="status"
              className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs leading-relaxed text-amber-900"
            >
              <Info className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden="true" />
              <p>
                <span className="font-semibold">Setup required:</span> Firebase
                credentials are not set in <code className="font-mono">frontend/.env</code>.
                Configure the <code className="font-mono">VITE_FIREBASE_*</code> variables
                to enable live sign-in.
              </p>
            </div>
          )}

          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs sm:p-8">
            <div className="text-center">
              <div className="mb-4 flex justify-center">
                <Logo showWordmark={false} />
              </div>
              <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
                {isLogin ? 'Welcome back' : 'Create your account'}
              </h1>
              <p className="mt-1.5 text-sm text-slate-600">
                {isLogin
                  ? 'Sign in to access your Prompt2Plan workspace.'
                  : 'Get started with evidence-verified project briefs.'}
              </p>
            </div>

            <div className="mt-6 space-y-4">
              {authError && (
                <div
                  role="alert"
                  className="flex items-start gap-2.5 rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs leading-relaxed text-rose-800"
                >
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" aria-hidden="true" />
                  <span>{authError}</span>
                </div>
              )}

              {successMessage && (
                <div
                  role="status"
                  className="flex items-start gap-2.5 rounded-lg border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-xs leading-relaxed text-emerald-800"
                >
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" aria-hidden="true" />
                  <span>{successMessage}</span>
                </div>
              )}

              <GoogleAuthButton
                onClick={() => void handleGoogleAuth()}
                isLoading={isGoogleSubmitting}
                disabled={isEmailSubmitting}
                label={isLogin ? 'Continue with Google' : 'Sign up with Google'}
              />

              <div className="relative py-1">
                <div className="absolute inset-0 flex items-center" aria-hidden="true">
                  <div className="w-full border-t border-slate-200" />
                </div>
                <div className="relative flex justify-center">
                  <span className="bg-white px-3 text-xs font-medium text-slate-500">
                    or continue with email
                  </span>
                </div>
              </div>

              {isLogin ? (
                <LoginForm
                  onSubmit={handleLogin}
                  onForgotPassword={handleForgotPassword}
                  isLoading={isEmailSubmitting}
                  disabled={isBusy && !isEmailSubmitting}
                />
              ) : (
                <SignupForm
                  onSubmit={handleSignup}
                  isLoading={isEmailSubmitting}
                  disabled={isBusy && !isEmailSubmitting}
                />
              )}
            </div>

            <p className="mt-6 text-center text-sm text-slate-600">
              {isLogin ? (
                <>
                  Don&apos;t have an account?{' '}
                  <Link
                    to="/signup"
                    className="font-semibold text-blue-600 hover:text-blue-700"
                  >
                    Sign up
                  </Link>
                </>
              ) : (
                <>
                  Already have an account?{' '}
                  <Link
                    to="/login"
                    className="font-semibold text-blue-600 hover:text-blue-700"
                  >
                    Login
                  </Link>
                </>
              )}
            </p>
          </div>
        </div>
      </main>
    </div>
  )
}
