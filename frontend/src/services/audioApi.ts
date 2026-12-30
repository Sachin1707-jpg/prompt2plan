import { AnalysisApiError, getApiBaseUrl } from './analysisApi'
import { getCurrentIdToken } from './firebase'

export const MAX_AUDIO_FILE_SIZE_BYTES = 25 * 1024 * 1024 // 25 MB
export const SUPPORTED_AUDIO_EXTENSIONS = [
  '.mp3',
  '.wav',
  '.m4a',
  '.mp4',
  '.webm',
  '.ogg',
  '.flac',
] as const

export const AUDIO_ACCEPT_ATTR =
  '.mp3,.wav,.m4a,.mp4,.webm,.ogg,.flac,audio/mpeg,audio/mp3,audio/wav,audio/m4a,audio/mp4,audio/webm,audio/ogg,audio/flac,video/mp4,video/webm'

export type AudioLanguageOption = 'auto' | 'en' | 'hi' | 'hinglish' | 'other'

export interface AudioTranscribeResponse {
  transcript: string
  detected_language: string | null
  duration_seconds: number | null
  speech_detected: boolean
  quality_notes: string | null
  model: string
  status: 'completed' | 'no_speech'
  filename: string
  mime_type: string
  size_bytes: number
  transfer_mode: 'inline' | 'files_api'
}

export interface CleanProjectRequestResponse {
  clean_project_request: string
  model: string
}

export interface AudioProvenancePayload {
  original_transcript?: string
  edited_transcript?: string
  approved_project_request?: string
  transcription_model?: string
  detected_language?: string
  audio_duration_seconds?: number
  audio_filename?: string
  audio_mime_type?: string
  transcribed_at?: string
}

export function validateClientAudioFile(file: File): string | null {
  const name = file.name.toLowerCase()
  const hasValidExt = SUPPORTED_AUDIO_EXTENSIONS.some((ext) => name.endsWith(ext))
  if (!hasValidExt) {
    return `Unsupported file format. Allowed: ${SUPPORTED_AUDIO_EXTENSIONS.map((e) => e.slice(1).toUpperCase()).join(', ')}.`
  }
  if (file.size === 0) {
    return 'The selected audio file is empty.'
  }
  if (file.size > MAX_AUDIO_FILE_SIZE_BYTES) {
    return 'File exceeds the 25 MB upload limit. Please compress or split the recording and try again.'
  }
  return null
}

export function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

async function parseErrorResponse(response: Response): Promise<AnalysisApiError> {
  let message = `Request failed with HTTP status ${response.status}.`
  let code: string | undefined
  try {
    const body = (await response.json()) as {
      error?: { code?: string; message?: string }
    }
    if (body?.error?.message) message = body.error.message
    code = body?.error?.code
  } catch {
    // fallback message
  }
  return new AnalysisApiError(message, { status: response.status, code })
}

export async function transcribeAudioRecording(
  file: File,
  language: AudioLanguageOption = 'auto',
  customLanguage = '',
  signal?: AbortSignal,
): Promise<AudioTranscribeResponse> {
  const validationError = validateClientAudioFile(file)
  if (validationError) {
    throw new AnalysisApiError(validationError, { status: 400, code: 'invalid_audio_file' })
  }

  const token = await getCurrentIdToken()
  if (!token) {
    throw new AnalysisApiError(
      'Your session could not be verified. Please log in again.',
      { status: 401, code: 'unauthorized' },
    )
  }

  const formData = new FormData()
  formData.append('file', file)
  formData.append(
    'language',
    language === 'other' && customLanguage.trim() ? customLanguage.trim() : language,
  )

  let response: Response
  try {
    response = await fetch(`${getApiBaseUrl()}/api/audio/transcribe`, {
      method: 'POST',
      headers: {
        Accept: 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: formData,
      signal,
    })
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') {
      throw new AnalysisApiError('Transcription cancelled.', { code: 'cancelled' })
    }
    throw new AnalysisApiError(
      `Could not reach the Prompt2Plan backend at ${getApiBaseUrl()}.`,
      { code: 'network_error' },
    )
  }

  if (!response.ok) {
    throw await parseErrorResponse(response)
  }

  return (await response.json()) as AudioTranscribeResponse
}

export async function generateCleanProjectRequest(
  transcript: string,
  language?: string | null,
  signal?: AbortSignal,
): Promise<CleanProjectRequestResponse> {
  const token = await getCurrentIdToken()
  if (!token) {
    throw new AnalysisApiError(
      'Your session could not be verified. Please log in again.',
      { status: 401, code: 'unauthorized' },
    )
  }

  let response: Response
  try {
    response = await fetch(`${getApiBaseUrl()}/api/audio/clean-request`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({
        transcript: transcript.trim(),
        ...(language ? { language } : {}),
      }),
      signal,
    })
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') {
      throw new AnalysisApiError('Request generation cancelled.', { code: 'cancelled' })
    }
    throw new AnalysisApiError(
      `Could not reach the Prompt2Plan backend at ${getApiBaseUrl()}.`,
      { code: 'network_error' },
    )
  }

  if (!response.ok) {
    throw await parseErrorResponse(response)
  }

  return (await response.json()) as CleanProjectRequestResponse
}
