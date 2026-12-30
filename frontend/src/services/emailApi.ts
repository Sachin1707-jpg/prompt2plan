import { AnalysisApiError, getApiBaseUrl } from './analysisApi'
import { getCurrentIdToken } from './firebase'

export type EmailDraftStatus = 'draft' | 'sent' | 'failed'

export interface EmailProviderStatus {
  configured: boolean
  provider: 'gmail_api' | 'smtp' | 'mailto_fallback'
}

export interface GmailOAuthStatus {
  oauthConnected: boolean
  oauthConfigured: boolean
  googleEmail: string | null
}

export interface EmailDraft {
  id: string
  conversationId: string
  recipientEmail: string
  subject: string
  body: string
  status: EmailDraftStatus
  createdAt: string
  updatedAt: string
  sentAt: string | null
}

interface ApiEmailDraft {
  id: string
  conversation_id: string
  recipient_email: string
  subject: string
  body: string
  status: EmailDraftStatus
  created_at: string
  updated_at: string
  sent_at: string | null
}

function mapDraft(api: ApiEmailDraft): EmailDraft {
  return {
    id: api.id,
    conversationId: api.conversation_id,
    recipientEmail: api.recipient_email,
    subject: api.subject,
    body: api.body,
    status: api.status,
    createdAt: api.created_at,
    updatedAt: api.updated_at,
    sentAt: api.sent_at,
  }
}

async function emailFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const token = await getCurrentIdToken()
  if (!token) {
    throw new AnalysisApiError(
      'Your session could not be verified. Please log in again.',
      { status: 401, code: 'unauthorized' },
    )
  }

  let response: Response
  try {
    response = await fetch(`${getApiBaseUrl()}${path}`, {
      ...init,
      headers: {
        Accept: 'application/json',
        ...(init.body ? { 'Content-Type': 'application/json' } : {}),
        Authorization: `Bearer ${token}`,
        ...(init.headers ?? {}),
      },
    })
  } catch {
    throw new AnalysisApiError(
      `Could not reach the Prompt2Plan backend at ${getApiBaseUrl()}.`,
      { code: 'network_error' },
    )
  }

  if (!response.ok) {
    let message = `Request failed with HTTP status ${response.status}.`
    let code: string | undefined
    try {
      const body = (await response.json()) as {
        error?: { code?: string; message?: string }
      }
      if (body?.error?.message) message = body.error.message
      code = body?.error?.code
    } catch {
      // keep fallback message
    }
    throw new AnalysisApiError(message, { status: response.status, code })
  }

  return response
}

export function buildMailtoUrl(
  recipientEmail: string,
  subject: string,
  body: string,
): string {
  const params = new URLSearchParams({
    subject,
    body,
  })
  return `mailto:${encodeURIComponent(recipientEmail.trim())}?${params.toString().replace(/\+/g, '%20')}`
}

export async function getEmailProviderStatus(): Promise<EmailProviderStatus> {
  const response = await emailFetch('/api/email/status')
  return (await response.json()) as EmailProviderStatus
}

export async function getGmailOAuthStatus(): Promise<GmailOAuthStatus> {
  const response = await emailFetch('/api/email/oauth/status')
  const data = (await response.json()) as {
    oauth_configured: boolean
    connected: boolean
    google_email: string | null
  }
  return {
    oauthConfigured: data.oauth_configured,
    oauthConnected: data.connected,
    googleEmail: data.google_email,
  }
}

export async function getGmailConnectUrl(
  redirectPath = '/dashboard/new',
): Promise<string> {
  const response = await emailFetch(
    `/api/email/oauth/connect?redirect_path=${encodeURIComponent(redirectPath)}`,
  )
  const data = (await response.json()) as { authorization_url: string }
  return data.authorization_url
}

export async function disconnectGmailAccount(): Promise<void> {
  await emailFetch('/api/email/oauth/disconnect', { method: 'DELETE' })
}

export async function listConversationEmailDrafts(
  conversationId: string,
): Promise<EmailDraft[]> {
  const response = await emailFetch(
    `/api/email/drafts/${encodeURIComponent(conversationId)}`,
  )
  const data = (await response.json()) as ApiEmailDraft[]
  return data.map(mapDraft)
}

export async function generateEmailDraft(
  conversationId: string,
  recipientEmail: string,
  regenerate = false,
): Promise<EmailDraft> {
  const response = await emailFetch('/api/email/generate', {
    method: 'POST',
    body: JSON.stringify({
      conversation_id: conversationId,
      recipient_email: recipientEmail.trim(),
      regenerate,
    }),
  })
  return mapDraft((await response.json()) as ApiEmailDraft)
}

export async function updateEmailDraft(
  draftId: string,
  patch: { recipientEmail?: string; subject?: string; body?: string },
): Promise<EmailDraft> {
  const response = await emailFetch(
    `/api/email/drafts/${encodeURIComponent(draftId)}`,
    {
      method: 'PATCH',
      body: JSON.stringify({
        ...(patch.recipientEmail !== undefined
          ? { recipient_email: patch.recipientEmail.trim() }
          : {}),
        ...(patch.subject !== undefined ? { subject: patch.subject } : {}),
        ...(patch.body !== undefined ? { body: patch.body } : {}),
      }),
    },
  )
  return mapDraft((await response.json()) as ApiEmailDraft)
}

export async function sendEmailDraft(payload: {
  draftId: string
  recipientEmail: string
  subject: string
  body: string
  confirmSend: boolean
}): Promise<EmailDraft> {
  const response = await emailFetch('/api/email/send', {
    method: 'POST',
    body: JSON.stringify({
      draft_id: payload.draftId,
      recipient_email: payload.recipientEmail.trim(),
      subject: payload.subject,
      body: payload.body,
      confirm_send: payload.confirmSend,
    }),
  })
  return mapDraft((await response.json()) as ApiEmailDraft)
}
