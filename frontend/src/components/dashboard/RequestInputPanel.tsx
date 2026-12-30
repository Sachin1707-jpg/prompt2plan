import { useState } from 'react'
import { Eraser, FileText, Loader2, Mic, Sparkles } from 'lucide-react'
import { MAX_REQUEST_LENGTH } from '../../services/analysisApi'
import type { AudioProvenancePayload } from '../../services/audioApi'
import { cn } from '../../utils/cn'
import { Button } from '../common/Button'
import { Card } from '../common/Card'
import { ErrorBanner } from '../common/ErrorBanner'
import { AudioUploadWorkflow } from './AudioUploadWorkflow'

interface RequestInputPanelProps {
  value: string
  onChange: (value: string) => void
  onAnalyse: () => void
  onAnalyseFromAudio: (
    approvedProjectRequest: string,
    provenance: AudioProvenancePayload,
  ) => void
  onClear: () => void
  isLoading: boolean
  error: string | null
  onDismissError: () => void
}

export function RequestInputPanel({
  value,
  onChange,
  onAnalyse,
  onAnalyseFromAudio,
  onClear,
  isLoading,
  error,
  onDismissError,
}: RequestInputPanelProps) {
  const [inputMode, setInputMode] = useState<'text' | 'audio'>('text')
  const charCount = value.length
  const trimmedLength = value.trim().length
  const isNearLimit = charCount > MAX_REQUEST_LENGTH * 0.9

  return (
    <div className="space-y-5">
      {/* Input Mode Switcher */}
      <div
        role="tablist"
        aria-label="Project request input mode"
        className="inline-flex rounded-xl border border-slate-200 bg-slate-100/80 p-1"
      >
        <button
          type="button"
          role="tab"
          aria-selected={inputMode === 'text'}
          onClick={() => setInputMode('text')}
          className={cn(
            'inline-flex cursor-pointer items-center gap-2 rounded-lg px-3.5 py-2 text-xs font-semibold transition-colors sm:text-sm',
            inputMode === 'text'
              ? 'bg-white text-blue-700 shadow-xs'
              : 'text-slate-600 hover:text-slate-900',
          )}
        >
          <FileText className="h-4 w-4" aria-hidden="true" />
          Paste Text
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={inputMode === 'audio'}
          onClick={() => setInputMode('audio')}
          className={cn(
            'inline-flex cursor-pointer items-center gap-2 rounded-lg px-3.5 py-2 text-xs font-semibold transition-colors sm:text-sm',
            inputMode === 'audio'
              ? 'bg-white text-blue-700 shadow-xs'
              : 'text-slate-600 hover:text-slate-900',
          )}
        >
          <Mic className="h-4 w-4" aria-hidden="true" />
          Upload Audio Recording
        </button>
      </div>

      {error && (
        <ErrorBanner
          message={error}
          onDismiss={onDismissError}
          onRetry={inputMode === 'text' && trimmedLength > 0 ? onAnalyse : undefined}
        />
      )}

      {inputMode === 'audio' ? (
        <AudioUploadWorkflow
          onApproveAndAnalyze={onAnalyseFromAudio}
          onSwitchToText={() => setInputMode('text')}
          isAnalyzing={isLoading}
        />
      ) : (
        <Card padding="lg" className="space-y-4">
          <div className="flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <label
                htmlFor="project-request-input"
                className="text-base font-semibold text-slate-900"
              >
                Client project request
              </label>
              <p className="mt-0.5 text-sm text-slate-600">
                Paste an email, Slack thread, call transcript, or raw scope note to generate a verified brief.
              </p>
            </div>
            {value.length > 0 && (
              <Button
                variant="ghost"
                size="sm"
                onClick={onClear}
                disabled={isLoading}
              >
                <Eraser className="h-3.5 w-3.5" aria-hidden="true" />
                Clear text
              </Button>
            )}
          </div>

          <textarea
            id="project-request-input"
            value={value}
            onChange={(e) => onChange(e.target.value.slice(0, MAX_REQUEST_LENGTH))}
            placeholder="Example: Build a modern e-commerce website with login and payment functionality."
            rows={11}
            disabled={isLoading}
            className="w-full resize-y rounded-lg border border-slate-300 bg-white px-4 py-3 text-sm leading-relaxed text-slate-900 placeholder:text-slate-400 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20 disabled:bg-slate-50 disabled:text-slate-500"
          />

          <div className="flex flex-col gap-3 border-t border-slate-100 pt-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex flex-wrap items-center gap-3 text-xs">
              <span
                className={
                  isNearLimit
                    ? 'font-medium text-amber-700 tabular-nums'
                    : 'text-slate-500 tabular-nums'
                }
              >
                {charCount.toLocaleString()} / {MAX_REQUEST_LENGTH.toLocaleString()} characters
              </span>
            </div>

            <Button
              size="lg"
              onClick={onAnalyse}
              disabled={isLoading || trimmedLength === 0}
              className="w-full sm:w-auto"
            >
              {isLoading ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                  Analysing request…
                </>
              ) : (
                <>
                  <Sparkles className="h-4 w-4" aria-hidden="true" />
                  Analyse request
                </>
              )}
            </Button>
          </div>
        </Card>
      )}
    </div>
  )
}
