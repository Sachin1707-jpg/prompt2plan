import { useEffect, useRef, useState, type DragEvent } from 'react'
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  Edit3,
  FileAudio,
  Loader2,
  Mic,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Trash2,
  UploadCloud,
  X,
} from 'lucide-react'
import { MAX_REQUEST_LENGTH } from '../../services/analysisApi'
import {
  AUDIO_ACCEPT_ATTR,
  formatFileSize,
  generateCleanProjectRequest,
  transcribeAudioRecording,
  validateClientAudioFile,
  type AudioLanguageOption,
  type AudioProvenancePayload,
  type AudioTranscribeResponse,
} from '../../services/audioApi'
import { Badge } from '../common/Badge'
import { Button } from '../common/Button'
import { Card } from '../common/Card'

interface AudioUploadWorkflowProps {
  onApproveAndAnalyze: (
    approvedProjectRequest: string,
    provenance: AudioProvenancePayload,
  ) => void
  onSwitchToText: () => void
  isAnalyzing: boolean
}

type WorkflowStep = 'upload' | 'transcribing' | 'review_transcript' | 'cleaning' | 'review_request'

export function AudioUploadWorkflow({
  onApproveAndAnalyze,
  onSwitchToText,
  isAnalyzing,
}: AudioUploadWorkflowProps) {
  const fileInputRef = useRef<HTMLInputElement | null>(null)
  const abortRef = useRef<AbortController | null>(null)

  const [step, setStep] = useState<WorkflowStep>('upload')
  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [audioUrl, setAudioUrl] = useState<string | null>(null)
  const [isDragging, setIsDragging] = useState(false)

  const [language, setLanguage] = useState<AudioLanguageOption>('auto')
  const [customLanguage, setCustomLanguage] = useState('')

  const [transcription, setTranscription] = useState<AudioTranscribeResponse | null>(null)
  const [transcribedAt, setTranscribedAt] = useState<string | null>(null)
  const [editedTranscript, setEditedTranscript] = useState('')
  const [isEditingTranscript, setIsEditingTranscript] = useState(false)

  const [cleanRequest, setCleanRequest] = useState('')
  const [isEditingCleanRequest, setIsEditingCleanRequest] = useState(false)

  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  useEffect(() => {
    return () => {
      if (audioUrl) URL.revokeObjectURL(audioUrl)
      abortRef.current?.abort()
    }
  }, [audioUrl])

  const assignFile = (file: File | null) => {
    setError(null)
    setNotice(null)
    if (!file) return

    const validationError = validateClientAudioFile(file)
    if (validationError) {
      setError(validationError)
      return
    }

    if (audioUrl) URL.revokeObjectURL(audioUrl)
    setSelectedFile(file)
    setAudioUrl(URL.createObjectURL(file))
    setTranscription(null)
    setEditedTranscript('')
    setCleanRequest('')
    setStep('upload')
  }

  const handleRemoveFile = () => {
    abortRef.current?.abort()
    if (audioUrl) URL.revokeObjectURL(audioUrl)
    setSelectedFile(null)
    setAudioUrl(null)
    setTranscription(null)
    setEditedTranscript('')
    setCleanRequest('')
    setError(null)
    setNotice(null)
    setStep('upload')
    if (fileInputRef.current) fileInputRef.current.value = ''
  }

  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault()
    setIsDragging(false)
    const dropped = e.dataTransfer.files?.[0]
    if (dropped) assignFile(dropped)
  }

  const handleCancelOperation = () => {
    abortRef.current?.abort()
    abortRef.current = null
    setNotice('Processing cancelled.')
    setStep(transcription ? 'review_transcript' : 'upload')
  }

  const handleTranscribe = async () => {
    if (!selectedFile) {
      setError('Please select an audio recording first.')
      return
    }
    setError(null)
    setNotice(null)
    setStep('transcribing')

    const controller = new AbortController()
    abortRef.current = controller
    try {
      const result = await transcribeAudioRecording(
        selectedFile,
        language,
        customLanguage,
        controller.signal,
      )
      setTranscription(result)
      setTranscribedAt(new Date().toISOString())
      setEditedTranscript(result.transcript)
      setIsEditingTranscript(false)
      setStep('review_transcript')
      if (result.status === 'no_speech') {
        setNotice(
          'No intelligible speech was detected in this recording. You can retry, edit manually, or switch to Paste Text.',
        )
      }
    } catch (err) {
      if (err instanceof Error && err.message === 'Transcription cancelled.') {
        setStep('upload')
        return
      }
      setError(
        err instanceof Error
          ? err.message
          : 'Audio transcription failed. Please retry or switch to Paste Text.',
      )
      setStep('upload')
    } finally {
      abortRef.current = null
    }
  }

  const handleGenerateCleanRequest = async () => {
    const trimmed = editedTranscript.trim()
    if (!trimmed) {
      setError('Transcript cannot be empty. Record or type content before continuing.')
      return
    }
    setError(null)
    setNotice(null)
    setStep('cleaning')

    const controller = new AbortController()
    abortRef.current = controller
    try {
      const langLabel =
        language === 'auto'
          ? transcription?.detected_language
          : language === 'other'
            ? customLanguage.trim() || transcription?.detected_language
            : language
      const result = await generateCleanProjectRequest(
        trimmed,
        langLabel,
        controller.signal,
      )
      setCleanRequest(result.clean_project_request.slice(0, MAX_REQUEST_LENGTH))
      setIsEditingCleanRequest(false)
      setStep('review_request')
    } catch (err) {
      if (err instanceof Error && err.message === 'Request generation cancelled.') {
        setStep('review_transcript')
        return
      }
      setError(
        err instanceof Error
          ? err.message
          : 'Could not convert the transcript into a clean project request. Please retry.',
      )
      setStep('review_transcript')
    } finally {
      abortRef.current = null
    }
  }

  const handleApproveAndAnalyze = () => {
    const trimmed = cleanRequest.trim()
    if (!trimmed) {
      setError('The project request cannot be empty before analysis.')
      return
    }
    setError(null)
    const provenance: AudioProvenancePayload = {
      original_transcript: transcription?.transcript ?? undefined,
      edited_transcript: editedTranscript.trim() || undefined,
      approved_project_request: trimmed,
      transcription_model: transcription?.model ?? undefined,
      detected_language: transcription?.detected_language ?? undefined,
      audio_duration_seconds: transcription?.duration_seconds ?? undefined,
      audio_filename: transcription?.filename ?? selectedFile?.name,
      audio_mime_type: transcription?.mime_type ?? undefined,
      transcribed_at: transcribedAt ?? undefined,
    }
    onApproveAndAnalyze(trimmed, provenance)
  }

  const stepOrder: WorkflowStep[] = [
    'upload',
    'review_transcript',
    'review_request',
  ]
  const currentIndicator =
    step === 'transcribing'
      ? 'upload'
      : step === 'cleaning'
        ? 'review_transcript'
        : step

  return (
    <div className="space-y-4">
      {/* Compact step progress */}
      <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500">
        {[
          { key: 'upload', label: '1. Upload & transcribe' },
          { key: 'review_transcript', label: '2. Review transcript' },
          { key: 'review_request', label: '3. Approve & analyze' },
        ].map((item, idx) => {
          const active = currentIndicator === item.key
          const done = stepOrder.indexOf(currentIndicator) > idx
          return (
            <div key={item.key} className="flex items-center gap-2">
              <span
                className={
                  active
                    ? 'rounded-full bg-blue-50 px-2.5 py-1 font-semibold text-blue-700'
                    : done
                      ? 'rounded-full bg-emerald-50 px-2.5 py-1 font-medium text-emerald-700'
                      : 'rounded-full bg-slate-100 px-2.5 py-1 font-medium text-slate-500'
                }
              >
                {item.label}
              </span>
              {idx < 2 && <ArrowRight className="h-3 w-3 text-slate-300" aria-hidden="true" />}
            </div>
          )
        })}
      </div>

      {error && (
        <div
          role="alert"
          className="flex flex-wrap items-start justify-between gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800"
        >
          <div className="flex items-start gap-2">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" aria-hidden="true" />
            <span>{error}</span>
          </div>
          <button
            type="button"
            onClick={onSwitchToText}
            className="cursor-pointer font-semibold text-rose-700 underline hover:text-rose-900"
          >
            Switch to Paste Text
          </button>
        </div>
      )}

      {notice && (
        <div
          role="status"
          className="flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" aria-hidden="true" />
          <span>{notice}</span>
        </div>
      )}

      {/* STEP 1: Upload & Transcribe */}
      {(step === 'upload' || step === 'transcribing') && (
        <Card padding="lg" className="space-y-4">
          <div className="flex items-start justify-between gap-3">
            <div>
              <h3 className="text-base font-semibold text-slate-900">
                Upload audio recording
              </h3>
              <p className="mt-0.5 text-sm text-slate-600">
                Upload a client call or voice note (MP3, WAV, M4A, MP4, WEBM, OGG, FLAC — max 25 MB).
              </p>
            </div>
            <Mic className="h-5 w-5 shrink-0 text-blue-600" aria-hidden="true" />
          </div>

          <input
            ref={fileInputRef}
            type="file"
            accept={AUDIO_ACCEPT_ATTR}
            aria-label="Upload audio file"
            className="sr-only"
            onChange={(e) => assignFile(e.target.files?.[0] ?? null)}
          />

          {!selectedFile ? (
            <div
              onDragOver={(e) => {
                e.preventDefault()
                setIsDragging(true)
              }}
              onDragLeave={() => setIsDragging(false)}
              onDrop={handleDrop}
              className={
                isDragging
                  ? 'flex flex-col items-center justify-center rounded-xl border-2 border-dashed border-blue-500 bg-blue-50/50 px-6 py-10 text-center transition-colors'
                  : 'flex flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-300 bg-slate-50/60 px-6 py-10 text-center transition-colors hover:border-blue-400'
              }
            >
              <UploadCloud className="h-8 w-8 text-blue-600" aria-hidden="true" />
              <p className="mt-3 text-sm font-medium text-slate-900">
                Drag and drop your audio recording here
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Supports English, Hindi, Hinglish, and auto-detected languages
              </p>
              <Button
                variant="secondary"
                size="sm"
                className="mt-4"
                onClick={() => fileInputRef.current?.click()}
              >
                Browse files
              </Button>
            </div>
          ) : (
            <div className="space-y-3 rounded-xl border border-slate-200 bg-slate-50/70 p-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex min-w-0 items-center gap-3">
                  <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-blue-100 text-blue-700">
                    <FileAudio className="h-4 w-4" aria-hidden="true" />
                  </div>
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold text-slate-900">
                      {selectedFile.name}
                    </p>
                    <p className="text-xs text-slate-500">
                      {formatFileSize(selectedFile.size)}
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <Button
                    variant="secondary"
                    size="sm"
                    disabled={step === 'transcribing'}
                    onClick={() => fileInputRef.current?.click()}
                  >
                    Replace
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    disabled={step === 'transcribing'}
                    onClick={handleRemoveFile}
                    aria-label="Remove recording"
                  >
                    <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                    Remove
                  </Button>
                </div>
              </div>

              {audioUrl && (
                <audio
                  controls
                  preload="metadata"
                  src={audioUrl}
                  className="w-full"
                  aria-label="Audio recording preview"
                />
              )}
            </div>
          )}

          {/* Optional language selector */}
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1">
              <label
                htmlFor="audio-language-select"
                className="text-xs font-medium text-slate-700"
              >
                Spoken language (optional)
              </label>
              <select
                id="audio-language-select"
                value={language}
                disabled={step === 'transcribing'}
                onChange={(e) => setLanguage(e.target.value as AudioLanguageOption)}
                className="h-9 w-full rounded-lg border border-slate-300 bg-white px-3 text-xs text-slate-900 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20"
              >
                <option value="auto">Auto Detect (Recommended)</option>
                <option value="en">English</option>
                <option value="hi">Hindi</option>
                <option value="hinglish">Hinglish (Hindi + English)</option>
                <option value="other">Other supported language</option>
              </select>
            </div>
            {language === 'other' && (
              <div className="space-y-1">
                <label
                  htmlFor="audio-custom-language"
                  className="text-xs font-medium text-slate-700"
                >
                  Specify language
                </label>
                <input
                  id="audio-custom-language"
                  type="text"
                  value={customLanguage}
                  disabled={step === 'transcribing'}
                  onChange={(e) => setCustomLanguage(e.target.value)}
                  placeholder="e.g., Marathi, Tamil, Spanish"
                  className="h-9 w-full rounded-lg border border-slate-300 bg-white px-3 text-xs text-slate-900 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20"
                />
              </div>
            )}
          </div>

          <div className="flex flex-col gap-3 border-t border-slate-100 pt-4 sm:flex-row sm:items-center sm:justify-between">
            <p className="flex items-center gap-1.5 text-[11px] text-slate-500">
              <ShieldCheck className="h-3.5 w-3.5 shrink-0 text-slate-400" aria-hidden="true" />
              Only upload recordings that you have permission or consent to use.
            </p>

            {step === 'transcribing' ? (
              <div className="flex items-center gap-2">
                <span className="inline-flex items-center gap-2 text-xs font-medium text-blue-700">
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                  Uploading &amp; transcribing with Gemini…
                </span>
                <Button variant="secondary" size="sm" onClick={handleCancelOperation}>
                  <X className="h-3.5 w-3.5" aria-hidden="true" />
                  Cancel
                </Button>
              </div>
            ) : (
              <Button
                size="lg"
                disabled={!selectedFile}
                onClick={() => void handleTranscribe()}
              >
                <Mic className="h-4 w-4" aria-hidden="true" />
                Transcribe recording
              </Button>
            )}
          </div>
        </Card>
      )}

      {/* STEP 2: Review & Edit Transcript */}
      {(step === 'review_transcript' || step === 'cleaning') && (
        <Card padding="lg" className="space-y-4">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h3 className="text-base font-semibold text-slate-900">
                Review &amp; edit transcript
              </h3>
              <p className="mt-0.5 text-xs text-slate-600">
                Correct any transcription errors before converting to a project request. Analysis will not start automatically.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-1.5">
              {transcription?.detected_language && (
                <Badge variant="blue">{transcription.detected_language}</Badge>
              )}
              {transcription?.duration_seconds != null && (
                <Badge variant="neutral">
                  {Math.round(transcription.duration_seconds)}s
                </Badge>
              )}
              {transcription?.model && (
                <Badge variant="neutral">{transcription.model}</Badge>
              )}
            </div>
          </div>

          {transcription?.quality_notes && (
            <p className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
              Audio note: {transcription.quality_notes}
            </p>
          )}

          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <label
                htmlFor="audio-transcript-editor"
                className="text-xs font-semibold text-slate-700"
              >
                Transcribed speech
              </label>
              <Button
                variant="ghost"
                size="sm"
                disabled={step === 'cleaning'}
                onClick={() => setIsEditingTranscript((prev) => !prev)}
              >
                <Edit3 className="h-3.5 w-3.5" aria-hidden="true" />
                {isEditingTranscript ? 'Done editing' : 'Edit Transcript'}
              </Button>
            </div>
            <textarea
              id="audio-transcript-editor"
              rows={9}
              readOnly={!isEditingTranscript}
              disabled={step === 'cleaning'}
              value={editedTranscript}
              onChange={(e) => setEditedTranscript(e.target.value)}
              placeholder="No speech detected — you can retry or enter text manually."
              className="w-full resize-y rounded-lg border border-slate-300 bg-white px-3.5 py-2.5 text-sm leading-relaxed text-slate-900 read-only:bg-slate-50 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20"
            />
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-4">
            <div className="flex flex-wrap items-center gap-2">
              <Button
                variant="secondary"
                size="sm"
                disabled={step === 'cleaning' || !selectedFile}
                onClick={() => void handleTranscribe()}
              >
                <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                Retry Transcription
              </Button>
              <Button
                variant="ghost"
                size="sm"
                disabled={step === 'cleaning'}
                onClick={handleRemoveFile}
              >
                Cancel
              </Button>
            </div>

            {step === 'cleaning' ? (
              <div className="flex items-center gap-2">
                <span className="inline-flex items-center gap-2 text-xs font-medium text-blue-700">
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                  Formatting clean project request…
                </span>
                <Button variant="secondary" size="sm" onClick={handleCancelOperation}>
                  Cancel
                </Button>
              </div>
            ) : (
              <Button
                disabled={!editedTranscript.trim()}
                onClick={() => void handleGenerateCleanRequest()}
              >
                <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                Use This Transcript
              </Button>
            )}
          </div>
        </Card>
      )}

      {/* STEP 3: Review & Approve Clean Project Request */}
      {step === 'review_request' && (
        <Card padding="lg" className="space-y-4">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h3 className="text-base font-semibold text-slate-900">
                Approve clean project request
              </h3>
              <p className="mt-0.5 text-xs text-slate-600">
                Review and edit the structured project request before running the Prompt2Plan analysis engine.
              </p>
            </div>
            <Badge variant="success">Ready for review</Badge>
          </div>

          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <label
                htmlFor="clean-project-request-editor"
                className="text-xs font-semibold text-slate-700"
              >
                Clean project request ({cleanRequest.length.toLocaleString()} / {MAX_REQUEST_LENGTH.toLocaleString()} chars)
              </label>
              <Button
                variant="ghost"
                size="sm"
                disabled={isAnalyzing}
                onClick={() => setIsEditingCleanRequest((prev) => !prev)}
              >
                <Edit3 className="h-3.5 w-3.5" aria-hidden="true" />
                {isEditingCleanRequest ? 'Done editing' : 'Edit Project Request'}
              </Button>
            </div>
            <textarea
              id="clean-project-request-editor"
              rows={9}
              readOnly={!isEditingCleanRequest}
              disabled={isAnalyzing}
              value={cleanRequest}
              onChange={(e) => setCleanRequest(e.target.value.slice(0, MAX_REQUEST_LENGTH))}
              className="w-full resize-y rounded-lg border border-slate-300 bg-white px-3.5 py-2.5 text-sm leading-relaxed text-slate-900 read-only:bg-slate-50 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20"
            />
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-4">
            <div className="flex flex-wrap items-center gap-2">
              <Button
                variant="secondary"
                size="sm"
                disabled={isAnalyzing}
                onClick={() => void handleGenerateCleanRequest()}
              >
                <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                Regenerate
              </Button>
              <Button
                variant="ghost"
                size="sm"
                disabled={isAnalyzing}
                onClick={() => setStep('review_transcript')}
              >
                Back to Transcript
              </Button>
            </div>

            <Button
              size="lg"
              disabled={isAnalyzing || !cleanRequest.trim()}
              onClick={handleApproveAndAnalyze}
            >
              {isAnalyzing ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                  Analysing…
                </>
              ) : (
                <>
                  <Sparkles className="h-4 w-4" aria-hidden="true" />
                  Approve and Analyze
                </>
              )}
            </Button>
          </div>
        </Card>
      )}
    </div>
  )
}
