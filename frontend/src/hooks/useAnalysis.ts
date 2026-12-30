import { useCallback, useState } from 'react'
import {
  analyzeProjectRequest,
  type AnalyzeSubmissionOptions,
} from '../services/analysisApi'
import type { AnalysisResult, ProjectBrief } from '../types/brief'

export function useAnalysis() {
  const [requestText, setRequestText] = useState('')
  const [conversationId, setConversationId] = useState<string | undefined>(undefined)
  const [analysis, setAnalysis] = useState<AnalysisResult | null>(null)
  const [brief, setBrief] = useState<ProjectBrief | null>(null)
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [hasUnsavedBriefChanges, setHasUnsavedBriefChanges] = useState(false)
  const [lastSavedLabel, setLastSavedLabel] = useState<string | null>(null)

  const markSavedNow = useCallback(() => {
    const time = new Date().toLocaleTimeString([], {
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    })
    setLastSavedLabel(`Saved locally at ${time}`)
  }, [])

  const runAnalysis = useCallback(
    async (
      textOverride?: string,
      targetConversationId?: string,
      sourceOptions?: Omit<AnalyzeSubmissionOptions, 'conversationId'>,
    ) => {
      const targetText = textOverride ?? requestText
      const activeConvId = targetConversationId ?? conversationId
      setIsLoading(true)
      setError(null)
      try {
        const result = await analyzeProjectRequest(targetText, {
          conversationId: activeConvId,
          ...sourceOptions,
        })
        setAnalysis(result)
        setConversationId(result.conversationId)
        setBrief(structuredClone(result.brief))
        setHasUnsavedBriefChanges(false)
        setLastSavedLabel(null)
        return result
      } catch (err) {
        const message =
          err instanceof Error
            ? err.message
            : 'Unable to analyze the project request. Please try again.'
        setError(message)
        return null
      } finally {
        setIsLoading(false)
      }
    },
    [requestText, conversationId],
  )

  const updateBrief = useCallback(
    (updater: ProjectBrief | ((prev: ProjectBrief) => ProjectBrief)) => {
      setBrief((prev) => {
        if (!prev) return prev
        return typeof updater === 'function' ? updater(prev) : updater
      })
      setHasUnsavedBriefChanges(true)
      markSavedNow()
    },
    [markSavedNow],
  )

  const resetBriefToOriginal = useCallback(() => {
    if (!analysis) return
    setBrief(structuredClone(analysis.brief))
    setHasUnsavedBriefChanges(false)
    setLastSavedLabel('Reset to original findings')
  }, [analysis])

  const loadAnalysis = useCallback((result: AnalysisResult) => {
    setRequestText(result.sourceRequest)
    setConversationId(result.conversationId ?? result.id)
    setAnalysis(result)
    setBrief(structuredClone(result.brief))
    setError(null)
    setHasUnsavedBriefChanges(false)
    setLastSavedLabel(null)
  }, [])

  const resetWorkspace = useCallback(() => {
    setRequestText('')
    setConversationId(undefined)
    setAnalysis(null)
    setBrief(null)
    setError(null)
    setHasUnsavedBriefChanges(false)
    setLastSavedLabel(null)
  }, [])

  const clearError = useCallback(() => {
    setError(null)
  }, [])

  return {
    requestText,
    setRequestText,
    conversationId,
    analysis,
    brief,
    isLoading,
    error,
    hasUnsavedBriefChanges,
    lastSavedLabel,
    runAnalysis,
    loadAnalysis,
    updateBrief,
    resetBriefToOriginal,
    resetWorkspace,
    clearError,
  }
}
