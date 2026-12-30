export function getAuthErrorMessage(error: unknown): string {
  const code =
    typeof error === 'object' && error !== null && 'code' in error
      ? String((error as { code?: unknown }).code)
      : ''

  switch (code) {
    case 'auth/popup-closed-by-user':
      return 'Google sign-in was cancelled before completing. Please try again.'
    case 'auth/cancelled-popup-request':
      return 'A sign-in popup was already open and was cancelled. Please try again.'
    case 'auth/popup-blocked':
      return 'Your browser blocked the sign-in popup. Allow popups for this site and try again.'
    case 'auth/unauthorized-domain':
      return 'This domain is not authorized for sign-in in Firebase Console. Add it under Authentication → Settings → Authorized domains.'
    case 'auth/invalid-credential':
    case 'auth/wrong-password':
    case 'auth/user-not-found':
      return 'Incorrect email or password. Please check your credentials and try again.'
    case 'auth/invalid-email':
      return 'Please enter a valid email address.'
    case 'auth/email-already-in-use':
      return 'An account with this email already exists. Try signing in instead.'
    case 'auth/weak-password':
      return 'Password is too weak. Use at least 6 characters.'
    case 'auth/operation-not-allowed':
      return 'This sign-in method is not enabled yet in Firebase Authentication.'
    case 'auth/too-many-requests':
      return 'Too many failed attempts. Please wait a moment before trying again.'
    case 'auth/network-request-failed':
      return 'Network error while contacting authentication service. Check your connection.'
    case 'auth/user-disabled':
      return 'This account has been disabled. Please contact support.'
    case 'auth/account-exists-with-different-credential':
      return 'An account already exists with this email using a different sign-in method.'
    default:
      if (error instanceof Error && error.message) {
        return error.message
      }
      return 'Authentication failed. Please try again.'
  }
}
