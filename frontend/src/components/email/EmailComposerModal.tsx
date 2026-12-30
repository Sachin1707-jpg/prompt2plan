import { useEffect, useState } from 'react'
import {
  AlertCircle,
  CheckCircle2,
  Edit3,
  ExternalLink,
  Eye,
  Info,
  Loader2,
  Mail,
  RefreshCw,
  Send,
  Unlink,
  X,
} from 'lucide-react'
import {
  buildMailtoUrl,
  disconnectGmailAccount,
  generateEmailDraft,
  getGmailConnectUrl,
  getGmailOAuthStatus,
  sendEmailDraft,
  updateEmailDraft,
  type EmailDraft,
  type GmailOAuthStatus,
} from '../../services/emailApi'
import { Badge } from '../common/Badge'
import { Button } from '../common/Button'

interface EmailComposerModalProps {
  isOpen: boolean
  onClose: () => void
  conversationId?: string
  projectTitle: string
  existingDrafts: EmailDraft[]
  onDraftsChanged: (drafts: EmailDraft[]) => void
}

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

function statusBadgeVariant(status: EmailDraft['status']) {
  if (status === 'sent') return 'success'
  if (status === 'failed') return 'danger'
  return 'warning'
}

export function EmailComposerModal({
  isOpen,
  onClose,
  conversationId,
  projectTitle,
  existingDrafts,
  onDraftsChanged,
}: EmailComposerModalProps) {
  const [recipientEmail, setRecipientEmail] = useState('')
  const [subject, setSubject] = useState('')
  const [body, setBody] = useState('')
  const [activeDraft, setActiveDraft] = useState<EmailDraft | null>(null)
  const [gmailStatus, setGmailStatus] = useState<GmailOAuthStatus | null>(null)

  const [isEditing, setIsEditing] = useState(false)
  const [showConfirmSend, setShowConfirmSend] = useState(false)

  const [isGenerating, setIsGenerating] = useState(false)
  const [isSavingEdits, setIsSavingEdits] = useState(false)
  const [isSending, setIsSending] = useState(false)
  const [isConnectingGmail, setIsConnectingGmail] = useState(false)
  const [isDisconnectingGmail, setIsDisconnectingGmail] = useState(false)

  const [error, setError] = useState<string | null>(null)
  const [successMessage, setSuccessMessage] = useState<string | null>(null)

  useEffect(() => {
    if (!isOpen) return
    setError(null)
    setSuccessMessage(null)
    setShowConfirmSend(false)

    const latest = existingDrafts[0] ?? null
    if (latest) {
      setActiveDraft(latest)
      setRecipientEmail(latest.recipientEmail)
      setSubject(latest.subject)
      setBody(latest.body)
      setIsEditing(false)
    } else {
      setActiveDraft(null)
      setRecipientEmail('')
      setSubject('')
      setBody('')
      setIsEditing(false)
    }

    let cancelled = false
    void getGmailOAuthStatus()
      .then((status) => {
        if (!cancelled) setGmailStatus(status)
      })
      .catch(() => {
        if (!cancelled) {
          setGmailStatus({
            oauthConfigured: false,
            oauthConnected: false,
            googleEmail: null,
          })
        }
      })

    return () => {
      cancelled = true
    }
    // Initialize form state only when the modal opens (not on every draft update).
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isOpen])

  if (!isOpen) return null

  const trimmedRecipient = recipientEmail.trim()
  const isRecipientValid = EMAIL_PATTERN.test(trimmedRecipient)
  const hasDraft = Boolean(activeDraft)
  const gmailConnected = Boolean(gmailStatus?.oauthConnected)
  const gmailConfigured = Boolean(gmailStatus?.oauthConfigured)

  const handleConnectGmail = async () => {
    setError(null)
    setSuccessMessage(null)
    setIsConnectingGmail(true)
    try {
      const authUrl = await getGmailConnectUrl('/dashboard/new')
      window.location.assign(authUrl)
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Could not start Google authorization.',
      )
      setIsConnectingGmail(false)
    }
  }

  const handleDisconnectGmail = async () => {
    setError(null)
    setSuccessMessage(null)
    setIsDisconnectingGmail(true)
    try {
      await disconnectGmailAccount()
      setGmailStatus((prev) => ({
        oauthConfigured: prev?.oauthConfigured ?? true,
        oauthConnected: false,
        googleEmail: null,
      }))
      setShowConfirmSend(false)
      setSuccessMessage('Gmail account disconnected and stored authorization removed.')
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Unable to disconnect Gmail.',
      )
    } finally {
      setIsDisconnectingGmail(false)
    }
  }

  const handleGenerate = async (regenerate: boolean) => {
    setError(null)
    setSuccessMessage(null)
    setShowConfirmSend(false)

    if (!conversationId) {
      setError('This analysis must be saved to a conversation before generating an email.')
      return
    }
    if (!isRecipientValid) {
      setError('Please enter a valid client email address first.')
      return
    }

    setIsGenerating(true)
    try {
      const draft = await generateEmailDraft(
        conversationId,
        trimmedRecipient,
        regenerate,
      )
      setActiveDraft(draft)
      setSubject(draft.subject)
      setBody(draft.body)
      setIsEditing(false)
      onDraftsChanged([draft, ...existingDrafts.filter((d) => d.id !== draft.id)])
      setSuccessMessage(
        regenerate
          ? 'Draft regenerated and saved. Review before sending.'
          : 'Clarification email draft generated and saved. Review before sending.',
      )
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to generate email draft. Please try again.',
      )
    } finally {
      setIsGenerating(false)
    }
  }

  const handleSaveEdits = async () => {
    if (!activeDraft) return
    setError(null)
    setSuccessMessage(null)
    if (!isRecipientValid) {
      setError('Please enter a valid client email address.')
      return
    }
    if (!subject.trim() || !body.trim()) {
      setError('Email subject and body cannot be empty.')
      return
    }

    setIsSavingEdits(true)
    try {
      const updated = await updateEmailDraft(activeDraft.id, {
        recipientEmail: trimmedRecipient,
        subject: subject.trim(),
        body: body.trim(),
      })
      setActiveDraft(updated)
      setIsEditing(false)
      onDraftsChanged(
        existingDrafts.map((d) => (d.id === updated.id ? updated : d)),
      )
      setSuccessMessage('Draft edits saved.')
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Unable to save draft edits.',
      )
    } finally {
      setIsSavingEdits(false)
    }
  }

  const handleRequestSend = () => {
    setError(null)
    setSuccessMessage(null)
    if (!activeDraft) {
      setError('Generate an email draft first.')
      return
    }
    if (activeDraft.status === 'sent') {
      setError('This email draft has already been sent.')
      return
    }
    if (!gmailConnected) {
      setError('Please connect your Gmail account before sending.')
      return
    }
    if (!isRecipientValid) {
      setError('Please enter a valid client email address.')
      return
    }
    if (!subject.trim() || !body.trim()) {
      setError('Email subject and body cannot be empty.')
      return
    }
    setShowConfirmSend(true)
  }

  const handleConfirmSend = async () => {
    if (!activeDraft) return
    setError(null)
    setSuccessMessage(null)
    setIsSending(true)
    try {
      const sent = await sendEmailDraft({
        draftId: activeDraft.id,
        recipientEmail: trimmedRecipient,
        subject: subject.trim(),
        body: body.trim(),
        confirmSend: true,
      })
      setActiveDraft(sent)
      setShowConfirmSend(false)
      setIsEditing(false)
      onDraftsChanged(
        existingDrafts.map((d) => (d.id === sent.id ? sent : d)),
      )
      setSuccessMessage(
        `Email sent from ${gmailStatus?.googleEmail || 'your Gmail account'} to ${sent.recipientEmail}.`,
      )
    } catch (err) {
      const apiCode =
        typeof err === 'object' && err !== null && 'code' in err
          ? String((err as { code?: unknown }).code)
          : ''
      const msg =
        err instanceof Error ? err.message : 'Failed to send email.'
      setError(msg)
      setShowConfirmSend(false)
      if (apiCode === 'gmail_reauth_required' || apiCode === 'gmail_not_connected') {
        setGmailStatus((prev) => ({
          oauthConfigured: prev?.oauthConfigured ?? true,
          oauthConnected: false,
          googleEmail: null,
        }))
      } else if (apiCode === 'conflict') {
        const sentDraft: EmailDraft = { ...activeDraft, status: 'sent' }
        setActiveDraft(sentDraft)
        onDraftsChanged(
          existingDrafts.map((d) => (d.id === sentDraft.id ? sentDraft : d)),
        )
      } else if (apiCode !== 'gmail_config_error' && activeDraft) {
        const failedDraft: EmailDraft = { ...activeDraft, status: 'failed' }
        setActiveDraft(failedDraft)
        onDraftsChanged(
          existingDrafts.map((d) => (d.id === failedDraft.id ? failedDraft : d)),
        )
      }
    } finally {
      setIsSending(false)
    }
  }

  const handleOpenMailto = () => {
    setError(null)
    if (!isRecipientValid) {
      setError('Please enter a valid client email address first.')
      return
    }
    const url = buildMailtoUrl(trimmedRecipient, subject.trim(), body.trim())
    window.open(url, '_blank', 'noopener,noreferrer')
    setSuccessMessage(
      'Opened draft in your default email app. Status remains Draft because Prompt2Plan cannot confirm delivery from an external mail app.',
    )
  }

  const isBusy =
    isGenerating ||
    isSavingEdits ||
    isSending ||
    isConnectingGmail ||
    isDisconnectingGmail

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="email-composer-title"
    >
      <div className="flex max-h-[90vh] w-full max-w-2xl flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xl">
        {/* Header */}
        <div className="flex items-start justify-between gap-4 border-b border-slate-200 px-6 py-4">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <Mail className="h-4 w-4 text-blue-600" aria-hidden="true" />
              <h2
                id="email-composer-title"
                className="text-base font-semibold text-slate-900"
              >
                Email Client
              </h2>
              {activeDraft && (
                <Badge variant={statusBadgeVariant(activeDraft.status)}>
                  {activeDraft.status.charAt(0).toUpperCase() +
                    activeDraft.status.slice(1)}
                </Badge>
              )}
            </div>
            <p className="mt-0.5 truncate text-xs text-slate-500">
              {projectTitle}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            disabled={isBusy}
            aria-label="Close email composer"
            className="inline-flex h-8 w-8 cursor-pointer items-center justify-center rounded-lg text-slate-400 hover:bg-slate-100 hover:text-slate-700 disabled:opacity-50"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 space-y-4 overflow-y-auto px-6 py-5">
          {/* Gmail connection banner */}
          {gmailStatus && (
            <div
              role="status"
              className={
                gmailConnected
                  ? 'flex flex-col gap-2 rounded-xl border border-emerald-200 bg-emerald-50/70 px-4 py-3 text-xs sm:flex-row sm:items-center sm:justify-between'
                  : 'flex flex-col gap-2 rounded-xl border border-blue-200 bg-blue-50/70 px-4 py-3 text-xs sm:flex-row sm:items-center sm:justify-between'
              }
            >
              <div className="flex items-start gap-2.5">
                {gmailConnected ? (
                  <CheckCircle2
                    className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600"
                    aria-hidden="true"
                  />
                ) : (
                  <Info
                    className="mt-0.5 h-4 w-4 shrink-0 text-blue-600"
                    aria-hidden="true"
                  />
                )}
                <div>
                  {gmailConnected ? (
                    <p className="text-emerald-900">
                      <span className="font-semibold">Gmail connected:</span>{' '}
                      Sending from <strong>{gmailStatus.googleEmail}</strong>
                    </p>
                  ) : gmailConfigured ? (
                    <p className="text-slate-700">
                      <span className="font-semibold text-slate-900">
                        Connect your Gmail account
                      </span>{' '}
                      to send clarification emails directly from your own address.
                    </p>
                  ) : (
                    <p className="text-slate-700">
                      Google OAuth is not configured on the backend yet. You can still generate drafts and open them in your default email app (<code className="font-mono">mailto:</code>).
                    </p>
                  )}
                </div>
              </div>

              {gmailConnected ? (
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => void handleDisconnectGmail()}
                  disabled={isBusy}
                  className="shrink-0 self-start text-rose-700 hover:bg-rose-100 hover:text-rose-800 sm:self-auto"
                >
                  <Unlink className="h-3.5 w-3.5" aria-hidden="true" />
                  {isDisconnectingGmail ? 'Disconnecting…' : 'Disconnect Gmail'}
                </Button>
              ) : gmailConfigured ? (
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => void handleConnectGmail()}
                  disabled={isBusy}
                  className="shrink-0 self-start sm:self-auto"
                >
                  {isConnectingGmail ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                  ) : (
                    <Mail className="h-3.5 w-3.5" aria-hidden="true" />
                  )}
                  Connect Gmail
                </Button>
              ) : null}
            </div>
          )}

          {error && (
            <div
              role="alert"
              className="flex items-start gap-2.5 rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-800"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" aria-hidden="true" />
              <span>{error}</span>
            </div>
          )}

          {successMessage && (
            <div
              role="status"
              className="flex items-start gap-2.5 rounded-lg border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-xs text-emerald-800"
            >
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" aria-hidden="true" />
              <span>{successMessage}</span>
            </div>
          )}

          {/* Recipient input */}
          <div className="space-y-1.5">
            <label
              htmlFor="client-recipient-email"
              className="text-xs font-medium text-slate-700"
            >
              Client email address <span className="text-rose-600">*</span>
            </label>
            <div className="flex flex-col gap-2 sm:flex-row">
              <input
                id="client-recipient-email"
                type="email"
                value={recipientEmail}
                onChange={(e) => setRecipientEmail(e.target.value)}
                placeholder="client@company.com"
                disabled={isBusy}
                className="h-9 flex-1 rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20 disabled:bg-slate-50"
              />
              {!hasDraft ? (
                <Button
                  onClick={() => void handleGenerate(false)}
                  disabled={isBusy}
                  className="shrink-0"
                >
                  {isGenerating ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                      Generating…
                    </>
                  ) : (
                    <>
                      <Mail className="h-4 w-4" aria-hidden="true" />
                      Generate Email
                    </>
                  )}
                </Button>
              ) : (
                <Button
                  variant="secondary"
                  onClick={() => void handleGenerate(true)}
                  disabled={isBusy}
                  className="shrink-0"
                >
                  {isGenerating ? (
                    <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                  ) : (
                    <RefreshCw className="h-4 w-4" aria-hidden="true" />
                  )}
                  Regenerate Draft
                </Button>
              )}
            </div>
            <p className="text-[11px] text-slate-500">
              Enter the recipient manually. Prompt2Plan never guesses email addresses.
            </p>
          </div>

          {/* Draft Preview / Editor */}
          {hasDraft && (
            <div className="space-y-3 rounded-xl border border-slate-200 bg-slate-50/50 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-2.5">
                <span className="text-xs font-semibold text-slate-700">
                  {isEditing ? 'Editing draft' : 'Email preview'}
                </span>
                <div className="flex items-center gap-2">
                  {isEditing ? (
                    <>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => {
                          if (activeDraft) {
                            setSubject(activeDraft.subject)
                            setBody(activeDraft.body)
                          }
                          setIsEditing(false)
                        }}
                        disabled={isBusy}
                      >
                        <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                        Preview
                      </Button>
                      <Button
                        size="sm"
                        onClick={() => void handleSaveEdits()}
                        disabled={isBusy}
                      >
                        {isSavingEdits ? 'Saving…' : 'Save Draft'}
                      </Button>
                    </>
                  ) : (
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => setIsEditing(true)}
                      disabled={isBusy}
                    >
                      <Edit3 className="h-3.5 w-3.5" aria-hidden="true" />
                      Edit Email
                    </Button>
                  )}
                </div>
              </div>

              {isEditing ? (
                <div className="space-y-3">
                  <div className="space-y-1">
                    <label
                      htmlFor="email-draft-subject"
                      className="text-xs font-medium text-slate-700"
                    >
                      Subject
                    </label>
                    <input
                      id="email-draft-subject"
                      type="text"
                      value={subject}
                      onChange={(e) => setSubject(e.target.value)}
                      disabled={isBusy}
                      className="h-9 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20"
                    />
                  </div>
                  <div className="space-y-1">
                    <label
                      htmlFor="email-draft-body"
                      className="text-xs font-medium text-slate-700"
                    >
                      Email body
                    </label>
                    <textarea
                      id="email-draft-body"
                      rows={10}
                      value={body}
                      onChange={(e) => setBody(e.target.value)}
                      disabled={isBusy}
                      className="w-full resize-y rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm leading-relaxed text-slate-900 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20"
                    />
                  </div>
                </div>
              ) : (
                <div className="space-y-2.5 rounded-lg border border-slate-200 bg-white p-4">
                  {gmailConnected && (
                    <p className="text-xs text-slate-500">
                      <span className="font-semibold text-slate-700">From:</span>{' '}
                      {gmailStatus?.googleEmail}
                    </p>
                  )}
                  <p className="text-xs text-slate-500">
                    <span className="font-semibold text-slate-700">To:</span>{' '}
                    {trimmedRecipient || '—'}
                  </p>
                  <p className="text-sm font-semibold text-slate-900">
                    {subject}
                  </p>
                  <div className="border-t border-slate-100 pt-2.5">
                    <p className="whitespace-pre-wrap text-sm leading-relaxed text-slate-700">
                      {body}
                    </p>
                  </div>
                </div>
              )}

              {activeDraft?.sentAt && (
                <p className="text-[11px] text-emerald-700">
                  Sent on {new Date(activeDraft.sentAt).toLocaleString()}
                </p>
              )}
            </div>
          )}

          {/* Explicit send confirmation step */}
          {showConfirmSend && hasDraft && (
            <div
              role="alertdialog"
              aria-labelledby="confirm-send-title"
              className="space-y-3 rounded-xl border border-amber-200 bg-amber-50 p-4"
            >
              <p
                id="confirm-send-title"
                className="text-sm font-semibold text-amber-900"
              >
                Send from {gmailStatus?.googleEmail} to {trimmedRecipient}?
              </p>
              <p className="text-xs text-amber-800">
                Please verify the recipient, subject, and body above. Once confirmed, this email will be sent immediately via your connected Gmail account.
              </p>
              <div className="flex flex-wrap gap-2">
                <Button
                  size="sm"
                  onClick={() => void handleConfirmSend()}
                  disabled={isSending}
                >
                  {isSending ? (
                    <>
                      <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                      Sending…
                    </>
                  ) : (
                    <>
                      <Send className="h-3.5 w-3.5" aria-hidden="true" />
                      Yes, Send Email
                    </>
                  )}
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => setShowConfirmSend(false)}
                  disabled={isSending}
                >
                  Cancel confirmation
                </Button>
              </div>
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-200 bg-slate-50 px-6 py-3.5">
          <Button variant="ghost" onClick={onClose} disabled={isBusy}>
            Cancel
          </Button>

          <div className="flex flex-wrap items-center gap-2">
            {hasDraft && (
              <Button
                variant="secondary"
                onClick={handleOpenMailto}
                disabled={isBusy}
              >
                <ExternalLink className="h-4 w-4" aria-hidden="true" />
                Open in Mail App
              </Button>
            )}
            {hasDraft &&
              gmailConnected &&
              activeDraft?.status !== 'sent' &&
              !showConfirmSend && (
                <Button onClick={handleRequestSend} disabled={isBusy}>
                  <Send className="h-4 w-4" aria-hidden="true" />
                  Send Email
                </Button>
              )}
          </div>
        </div>
      </div>
    </div>
  )
}
