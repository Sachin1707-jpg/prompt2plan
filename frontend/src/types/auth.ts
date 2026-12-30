export interface AuthUser {
  uid: string
  email: string
  displayName: string
  photoURL: string | null
  emailVerified: boolean
  providerId: string
}

export interface AuthContextValue {
  user: AuthUser | null
  isLoading: boolean
  isConfigured: boolean
  authError: string | null
  signedOutRedirect: boolean
  clearAuthError: () => void
  clearSignedOutRedirect: () => void
  signInWithGoogle: () => Promise<AuthUser>
  signInWithEmail: (email: string, password: string) => Promise<AuthUser>
  signUpWithEmail: (
    fullName: string,
    email: string,
    password: string,
  ) => Promise<AuthUser>
  sendPasswordReset: (email: string) => Promise<void>
  logout: () => Promise<void>
}
