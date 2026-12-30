import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react'
import {
  createUserWithEmailAndPassword,
  onAuthStateChanged,
  sendPasswordResetEmail,
  signInWithEmailAndPassword,
  signInWithPopup,
  signOut,
  updateProfile,
  type User,
} from 'firebase/auth'
import {
  createGoogleProvider,
  getFirebaseAuth,
  isFirebaseConfigured,
} from '../services/firebase'
import type { AuthContextValue, AuthUser } from '../types/auth'
import { getAuthErrorMessage } from '../utils/authErrors'

const AuthContext = createContext<AuthContextValue | undefined>(undefined)

function mapFirebaseUser(firebaseUser: User): AuthUser {
  const email = firebaseUser.email ?? ''
  const fallbackName = email ? email.split('@')[0] : 'User'
  const primaryProvider =
    firebaseUser.providerData[0]?.providerId ?? firebaseUser.providerId ?? 'password'

  return {
    uid: firebaseUser.uid,
    email,
    displayName: firebaseUser.displayName?.trim() || fallbackName,
    photoURL: firebaseUser.photoURL ?? null,
    emailVerified: firebaseUser.emailVerified,
    providerId: primaryProvider,
  }
}

const NOT_CONFIGURED_MESSAGE =
  'Firebase Authentication is not configured yet. Add VITE_FIREBASE_API_KEY, VITE_FIREBASE_AUTH_DOMAIN, VITE_FIREBASE_PROJECT_ID, and VITE_FIREBASE_APP_ID to frontend/.env and restart the dev server.'

interface AuthProviderProps {
  children: ReactNode
}

export function AuthProvider({ children }: AuthProviderProps) {
  const [user, setUser] = useState<AuthUser | null>(null)
  const [isLoading, setIsLoading] = useState<boolean>(isFirebaseConfigured)
  const [authError, setAuthError] = useState<string | null>(null)
  const [signedOutRedirect, setSignedOutRedirect] = useState(false)

  useEffect(() => {
    const auth = getFirebaseAuth()
    if (!auth) {
      setUser(null)
      setIsLoading(false)
      return
    }

    const unsubscribe = onAuthStateChanged(
      auth,
      (firebaseUser) => {
        setUser(firebaseUser ? mapFirebaseUser(firebaseUser) : null)
        setIsLoading(false)
      },
      (error) => {
        setAuthError(getAuthErrorMessage(error))
        setUser(null)
        setIsLoading(false)
      },
    )

    return unsubscribe
  }, [])

  const requireAuth = useCallback(() => {
    const auth = getFirebaseAuth()
    if (!auth) {
      setAuthError(NOT_CONFIGURED_MESSAGE)
      throw new Error(NOT_CONFIGURED_MESSAGE)
    }
    return auth
  }, [])

  const clearAuthError = useCallback(() => {
    setAuthError(null)
  }, [])

  const clearSignedOutRedirect = useCallback(() => {
    setSignedOutRedirect(false)
  }, [])

  const signInWithGoogle = useCallback(async () => {
    setAuthError(null)
    setSignedOutRedirect(false)
    const auth = requireAuth()
    try {
      const result = await signInWithPopup(auth, createGoogleProvider())
      const mapped = mapFirebaseUser(result.user)
      setUser(mapped)
      return mapped
    } catch (error) {
      const message = getAuthErrorMessage(error)
      setAuthError(message)
      throw new Error(message)
    }
  }, [requireAuth])

  const signInWithEmail = useCallback(
    async (email: string, password: string) => {
      setAuthError(null)
      setSignedOutRedirect(false)
      const auth = requireAuth()
      try {
        const result = await signInWithEmailAndPassword(
          auth,
          email.trim(),
          password,
        )
        const mapped = mapFirebaseUser(result.user)
        setUser(mapped)
        return mapped
      } catch (error) {
        const message = getAuthErrorMessage(error)
        setAuthError(message)
        throw new Error(message)
      }
    },
    [requireAuth],
  )

  const signUpWithEmail = useCallback(
    async (fullName: string, email: string, password: string) => {
      setAuthError(null)
      setSignedOutRedirect(false)
      const auth = requireAuth()
      try {
        const result = await createUserWithEmailAndPassword(
          auth,
          email.trim(),
          password,
        )
        const trimmedName = fullName.trim()
        if (trimmedName) {
          await updateProfile(result.user, { displayName: trimmedName })
        }
        const mapped = mapFirebaseUser({
          ...result.user,
          displayName: trimmedName || result.user.displayName,
        } as User)
        setUser(mapped)
        return mapped
      } catch (error) {
        const message = getAuthErrorMessage(error)
        setAuthError(message)
        throw new Error(message)
      }
    },
    [requireAuth],
  )

  const sendPasswordReset = useCallback(
    async (email: string) => {
      setAuthError(null)
      const auth = requireAuth()
      try {
        await sendPasswordResetEmail(auth, email.trim())
      } catch (error) {
        const message = getAuthErrorMessage(error)
        setAuthError(message)
        throw new Error(message)
      }
    },
    [requireAuth],
  )

  const logout = useCallback(async () => {
    setAuthError(null)
    const auth = getFirebaseAuth()
    if (!auth) {
      setSignedOutRedirect(true)
      setUser(null)
      return
    }
    try {
      await signOut(auth)
      setSignedOutRedirect(true)
      setUser(null)
    } catch (error) {
      const message = getAuthErrorMessage(error)
      setAuthError(message)
      throw new Error(message)
    }
  }, [])

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      isLoading,
      isConfigured: isFirebaseConfigured,
      authError,
      signedOutRedirect,
      clearAuthError,
      clearSignedOutRedirect,
      signInWithGoogle,
      signInWithEmail,
      signUpWithEmail,
      sendPasswordReset,
      logout,
    }),
    [
      user,
      isLoading,
      authError,
      signedOutRedirect,
      clearAuthError,
      clearSignedOutRedirect,
      signInWithGoogle,
      signInWithEmail,
      signUpWithEmail,
      sendPasswordReset,
      logout,
    ],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext)
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider')
  }
  return context
}
