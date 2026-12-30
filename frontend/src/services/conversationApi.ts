import type { AnalysisResult } from '../types/brief'
import {
  AnalysisApiError,
  getApiBaseUrl,
  mapApiResponseToAnalysisResult,
  type ApiAnalyzeResponse,
} from './analysisApi'
import { getCurrentIdToken } from './firebase'

export interface ConversationSummary {
  id: string
  title: string
  createdAt: string
  updatedAt: string
  messageCount: number
  lastMessagePreview: string | null
  latestAnalysis: AnalysisResult | null
}

interface ApiConversationResponse {
  id: string
  title: string
  created_at: string
  updated_at: string
  message_count: number
  last_message_preview: string | null
  latest_analysis: ApiAnalyzeResponse | null
}

export interface ConversationMessage {
  id: string
  conversationId: string
  role: 'user' | 'assistant'
  content: string
  metadata: Record<string, unknown> | null
  createdAt: string
}

interface ApiMessageResponse {
  id: string
  conversation_id: string
  role: 'user' | 'assistant'
  content: string
  metadata: Record<string, unknown> | null
  created_at: string
}

interface ApiConversationDetailResponse {
  conversation: ApiConversationResponse
  messages: ApiMessageResponse[]
}

function mapConversation(api: ApiConversationResponse): ConversationSummary {
  return {
    id: api.id,
    title: api.title,
    createdAt: api.created_at,
    updatedAt: api.updated_at,
    messageCount: api.message_count,
    lastMessagePreview: api.last_message_preview,
    latestAnalysis: api.latest_analysis
      ? mapApiResponseToAnalysisResult(
          {
            ...api.latest_analysis,
            conversation_id: api.id,
            conversation_title: api.title,
          },
          api.id,
        )
      : null,
  }
}

async function authorizedFetch(
  path: string,
  init: RequestInit = {},
): Promise<Response> {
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
      // keep default error message
    }
    throw new AnalysisApiError(message, { status: response.status, code })
  }

  return response
}

export async function listConversations(): Promise<ConversationSummary[]> {
  const response = await authorizedFetch('/api/conversations')
  const data = (await response.json()) as ApiConversationResponse[]
  return data.map(mapConversation)
}

export async function getConversationMessages(
  conversationId: string,
): Promise<{
  conversation: ConversationSummary
  messages: ConversationMessage[]
}> {
  const response = await authorizedFetch(
    `/api/conversations/${encodeURIComponent(conversationId)}/messages`,
  )
  const data = (await response.json()) as ApiConversationDetailResponse
  return {
    conversation: mapConversation(data.conversation),
    messages: data.messages.map((m) => ({
      id: m.id,
      conversationId: m.conversation_id,
      role: m.role,
      content: m.content,
      metadata: m.metadata,
      createdAt: m.created_at,
    })),
  }
}

export async function renameConversation(
  conversationId: string,
  title: string,
): Promise<ConversationSummary> {
  const response = await authorizedFetch(
    `/api/conversations/${encodeURIComponent(conversationId)}`,
    {
      method: 'PATCH',
      body: JSON.stringify({ title }),
    },
  )
  const data = (await response.json()) as ApiConversationResponse
  return mapConversation(data)
}

export async function deleteConversation(conversationId: string): Promise<void> {
  await authorizedFetch(
    `/api/conversations/${encodeURIComponent(conversationId)}`,
    { method: 'DELETE' },
  )
}
