import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { ApiAnalyzeResponse } from '../services/analysisApi'

const mockState = {
  currentUser: null as null | {
    uid: string
    email: string
    displayName: string
    photoURL: string | null
    emailVerified: boolean
    providerData: Array<{ providerId: string }>
    providerId: string
  },
  isConfigured: true,
}

const mockSignInWithPopup = vi.fn()
const mockSignInWithEmailAndPassword = vi.fn()
const mockCreateUserWithEmailAndPassword = vi.fn()
const mockUpdateProfile = vi.fn()
const mockSendPasswordResetEmail = vi.fn()
const mockSignOut = vi.fn()

vi.mock('../services/firebase', () => ({
  get isFirebaseConfigured() {
    return mockState.isConfigured
  },
  getFirebaseAuth: () => (mockState.isConfigured ? ({ __mock: true } as unknown) : null),
  createGoogleProvider: () => ({ providerId: 'google.com' }),
  getCurrentIdToken: async () => (mockState.currentUser ? 'mock-id-token' : null),
}))

vi.mock('firebase/auth', () => ({
  onAuthStateChanged: (
    _auth: unknown,
    callback: (user: typeof mockState.currentUser) => void,
  ) => {
    callback(mockState.currentUser)
    return () => {}
  },
  signInWithPopup: (...args: unknown[]) => mockSignInWithPopup(...args),
  signInWithEmailAndPassword: (...args: unknown[]) =>
    mockSignInWithEmailAndPassword(...args),
  createUserWithEmailAndPassword: (...args: unknown[]) =>
    mockCreateUserWithEmailAndPassword(...args),
  updateProfile: (...args: unknown[]) => mockUpdateProfile(...args),
  sendPasswordResetEmail: (...args: unknown[]) =>
    mockSendPasswordResetEmail(...args),
  signOut: (...args: unknown[]) => mockSignOut(...args),
}))

import { AppContent } from '../App'

const MOCK_USER = {
  uid: 'uid-123',
  email: 'alex@example.com',
  displayName: 'Alex Rivera',
  photoURL: 'https://example.com/alex.png',
  emailVerified: true,
  providerData: [{ providerId: 'google.com' }],
  providerId: 'firebase',
}

const MOCK_API_RESPONSE: ApiAnalyzeResponse = {
  original_request:
    'Build a modern e-commerce website with login and payment functionality.',
  summary: {
    title: 'E-Commerce Website Brief',
    project_type: 'E-Commerce',
    overview: 'Build an online store with login and payment functionality.',
    readiness: 'needs_clarification',
  },
  requirements: [
    {
      id: 'req-001',
      text: 'E-commerce website',
      category: 'Core Product',
      status: 'confirmed',
      evidence: 'e-commerce website',
      reason: 'Explicitly requested.',
    },
    {
      id: 'req-002',
      text: 'Payment functionality',
      category: 'Payments',
      status: 'confirmed',
      evidence: 'payment functionality',
      reason: 'Payment capability explicitly requested.',
    },
    {
      id: 'req-003',
      text: 'Visual style direction',
      category: 'Design & UX',
      status: 'unclear',
      evidence: 'modern',
      reason: 'No visual references provided.',
    },
    {
      id: 'req-004',
      text: 'Payment provider selection',
      category: 'Payments',
      status: 'missing',
      evidence: null,
      reason: 'No payment provider specified.',
    },
  ],
  vague_terms: [
    {
      term: 'modern',
      excerpt:
        'Build a modern e-commerce website with login and payment functionality.',
      issue: 'Subjective design descriptor.',
      suggestion: 'Share 2–3 reference websites.',
    },
  ],
  deliverables: ['Responsive storefront', 'Checkout integration'],
  responsibilities: { client: [], team: [] },
  constraints: [],
  questions: [
    {
      id: 'q-001',
      question: 'Which payment provider should be integrated?',
      priority: 'high',
      category: 'Payments',
      reason: 'Needed before checkout design.',
    },
  ],
  checklist: [
    {
      id: 'chk-001',
      text: 'Confirm payment provider',
      category: 'Payments',
      completed: false,
    },
  ],
  completeness: {
    score: 48,
    level: 'medium',
    confirmed_count: 2,
    unclear_count: 1,
    missing_count: 1,
    notes: 'Evaluated across applicable categories.',
    breakdown: {
      scope: 0.75,
      features: 0.5,
      deliverables: 1,
      timeline: 0,
    },
    not_applicable_categories: ['responsibilities', 'constraints'],
  },
  scope_risks: [
    {
      id: 'risk-001',
      title: 'Payment requested without provider specification',
      category: 'Payments',
      severity: 'high',
      description: 'No payment gateway specified.',
      mitigation: 'Confirm provider prior to estimation.',
    },
  ],
  generated_brief: {
    project_overview: {
      title: 'E-Commerce Website Brief',
      project_type: 'E-Commerce',
      summary: 'Build an online store with login and payment functionality.',
    },
    confirmed_requirements: ['E-commerce website', 'Payment functionality'],
    deliverables: ['Responsive storefront', 'Checkout integration'],
    features: ['E-commerce website', 'Payment functionality'],
    constraints: ['To be confirmed'],
    responsibilities: {
      client: ['To be confirmed'],
      team: ['To be confirmed'],
    },
    timeline: {
      deadline: 'To be confirmed',
      notes: 'No deadline specified in original request.',
    },
    unresolved_decisions: [
      {
        id: 'dec-001',
        text: 'Payment provider selection',
        status: 'missing',
        reason: 'No payment provider specified.',
        resolved: false,
      },
    ],
    client_questions: [
      {
        id: 'q-001',
        question: 'Which payment provider should be integrated?',
        priority: 'high',
        category: 'Payments',
        reason: 'Needed before checkout design.',
      },
    ],
    acceptance_criteria: ['To be confirmed'],
    checklist: [
      {
        id: 'chk-001',
        text: 'Confirm payment provider',
        category: 'Payments',
        completed: false,
      },
    ],
  },
}

function renderApp(initialEntries: string[] = ['/']) {
  return render(
    <MemoryRouter initialEntries={initialEntries}>
      <AppContent />
    </MemoryRouter>,
  )
}

async function runSampleAnalysisInsideDashboard(
  user: ReturnType<typeof userEvent.setup>,
) {
  mockState.currentUser = MOCK_USER
  const savedConv = {
    id: 'conv-1',
    title: 'E-Commerce Website Brief',
    created_at: '2026-12-29T18:00:00Z',
    updated_at: '2026-12-29T18:01:00Z',
    message_count: 2,
    last_message_preview: 'Build an online store with login and payment functionality.',
    latest_analysis: MOCK_API_RESPONSE,
  }
  let analyzed = false
  const fetchSpy = vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
    const url = String(input)
    if (url.endsWith('/api/analyze')) {
      analyzed = true
      return {
        ok: true,
        status: 200,
        json: async () => ({
          ...MOCK_API_RESPONSE,
          conversation_id: 'conv-1',
          conversation_title: 'E-Commerce Website Brief',
        }),
      } as Response
    }
    if (url.endsWith('/api/conversations')) {
      return {
        ok: true,
        status: 200,
        json: async () => (analyzed ? [savedConv] : []),
      } as Response
    }
    return { ok: true, status: 200, json: async () => ({}) } as Response
  })

  renderApp(['/dashboard/new'])
  const textarea = await screen.findByLabelText(/Client project request/i)
  await user.type(textarea, MOCK_API_RESPONSE.original_request)
  await user.click(screen.getByRole('button', { name: /Analyse request/i }))
  await screen.findByText(/Completeness: 48\/100/i)
  return fetchSpy
}

beforeEach(() => {
  mockState.currentUser = null
  mockState.isConfigured = true
  mockSignInWithPopup.mockReset()
  mockSignInWithEmailAndPassword.mockReset()
  mockCreateUserWithEmailAndPassword.mockReset()
  mockUpdateProfile.mockReset()
  mockSendPasswordResetEmail.mockReset()
  mockSignOut.mockReset()
  vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
    const url = String(input)
    if (url.endsWith('/api/conversations')) {
      return { ok: true, status: 200, json: async () => [] } as Response
    }
    return { ok: true, status: 200, json: async () => ({}) } as Response
  })
})

describe('Prompt2Plan Auth, Navigation & Workspace', () => {
  it('1, 2 & 3. opens landing page without login and navigates to Login and Sign Up', async () => {
    const user = userEvent.setup()
    renderApp(['/'])

    expect(
      screen.getByRole('heading', {
        name: /Turn unstructured client requests into clear, editable project briefs/i,
      }),
    ).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /^Login$/i }))
    expect(
      await screen.findByRole('heading', { name: /Welcome back/i }),
    ).toBeInTheDocument()

    await user.click(screen.getByRole('link', { name: /Sign up/i }))
    expect(
      await screen.findByRole('heading', { name: /Create your account/i }),
    ).toBeInTheDocument()
  })

  it('10. redirects unauthenticated dashboard access to login page', async () => {
    renderApp(['/dashboard'])
    expect(
      await screen.findByRole('heading', { name: /Welcome back/i }),
    ).toBeInTheDocument()
  })

  it('11. redirects authenticated users away from login and signup to dashboard', async () => {
    mockState.currentUser = MOCK_USER
    renderApp(['/login'])
    expect(
      await screen.findByText(/Welcome back, Alex Rivera/i),
    ).toBeInTheDocument()

    renderApp(['/signup'])
    expect(
      (await screen.findAllByText(/Welcome back, Alex Rivera/i)).length,
    ).toBeGreaterThanOrEqual(1)
  })

  it('4 & 7. signs in with Google (mocked SDK) and redirects to dashboard', async () => {
    const user = userEvent.setup()
    mockSignInWithPopup.mockResolvedValueOnce({ user: MOCK_USER })

    renderApp(['/login'])
    await user.click(screen.getByRole('button', { name: /Continue with Google/i }))

    expect(mockSignInWithPopup).toHaveBeenCalledTimes(1)
    expect(
      await screen.findByText(/Welcome back, Alex Rivera/i),
    ).toBeInTheDocument()
    expect(screen.getByText('alex@example.com')).toBeInTheDocument()
    expect(screen.getByText(/No recent briefs to show/i)).toBeInTheDocument()
  })

  it('5. registers with email/password, sets profile name, and redirects to dashboard', async () => {
    const user = userEvent.setup()
    mockCreateUserWithEmailAndPassword.mockResolvedValueOnce({
      user: { ...MOCK_USER, displayName: null, providerData: [{ providerId: 'password' }] },
    })
    mockUpdateProfile.mockResolvedValueOnce(undefined)

    renderApp(['/signup'])
    await user.type(screen.getByLabelText(/Full name/i), 'Sam Carter')
    await user.type(screen.getByLabelText(/Email address/i), 'sam@example.com')
    await user.type(screen.getByLabelText(/^Password$/i), 'secret123')
    await user.type(screen.getByLabelText(/Confirm password/i), 'secret123')
    await user.click(screen.getByRole('button', { name: /Create account/i }))

    expect(mockCreateUserWithEmailAndPassword).toHaveBeenCalledTimes(1)
    expect(mockUpdateProfile).toHaveBeenCalledTimes(1)
    expect(
      await screen.findByText(/Welcome back, Sam Carter/i),
    ).toBeInTheDocument()
  })

  it('6 & 12. toggles password visibility, shows auth errors, and logs in with email/password', async () => {
    const user = userEvent.setup()
    mockSignInWithPopup.mockRejectedValueOnce({
      code: 'auth/popup-closed-by-user',
    })
    mockSignInWithEmailAndPassword.mockRejectedValueOnce({
      code: 'auth/invalid-credential',
    })

    renderApp(['/login'])
    await user.click(screen.getByRole('button', { name: /Continue with Google/i }))
    expect(
      await screen.findByText(/cancelled before completing/i),
    ).toBeInTheDocument()

    const passwordInput = screen.getByLabelText(/^Password$/i) as HTMLInputElement
    expect(passwordInput.type).toBe('password')
    await user.click(screen.getByRole('button', { name: /Show password/i }))
    expect(passwordInput.type).toBe('text')

    await user.type(screen.getByLabelText(/Email address/i), 'alex@example.com')
    await user.type(passwordInput, 'wrongpass')
    await user.click(screen.getByRole('button', { name: /^Login$/i }))
    expect(
      await screen.findByText(/Incorrect email or password/i),
    ).toBeInTheDocument()

    mockSignInWithEmailAndPassword.mockResolvedValueOnce({ user: MOCK_USER })
    await user.click(screen.getByRole('button', { name: /^Login$/i }))
    expect(
      await screen.findByText(/Welcome back, Alex Rivera/i),
    ).toBeInTheDocument()
  })

  it('9. logs out from dashboard sidebar and redirects to landing page', async () => {
    const user = userEvent.setup()
    mockState.currentUser = MOCK_USER
    mockSignOut.mockResolvedValueOnce(undefined)

    renderApp(['/dashboard'])
    await screen.findByText(/Welcome back, Alex Rivera/i)

    await user.click(screen.getByRole('button', { name: /^Logout$/i }))
    expect(mockSignOut).toHaveBeenCalledTimes(1)
    expect(
      await screen.findByRole('heading', {
        name: /Turn unstructured client requests into clear, editable project briefs/i,
      }),
    ).toBeInTheDocument()
  })

  it('shows setup notice cleanly when Firebase env vars are not configured', () => {
    mockState.isConfigured = false
    renderApp(['/login'])
    expect(screen.getByText(/Setup required:/i)).toBeInTheDocument()
    expect(screen.getByText(/VITE_FIREBASE_\*/i)).toBeInTheDocument()
  })

  it('preserves full analysis, brief editor, checklist, copy, and real My Briefs state inside dashboard', async () => {
    const user = userEvent.setup()
    const fetchSpy = await runSampleAnalysisInsideDashboard(user)

    expect(
      fetchSpy.mock.calls.some(([url]) => String(url).endsWith('/api/analyze')),
    ).toBe(true)
    expect(screen.getByText('Original project request')).toBeInTheDocument()
    expect(screen.getByText('Payment provider selection')).toBeInTheDocument()

    // Edit brief and verify non-resetting state + copy (via top Workspace tab)
    const workspaceNav = screen.getByRole('navigation', {
      name: /Workspace sections/i,
    })
    await user.click(within(workspaceNav).getByRole('button', { name: /Project brief/i }))
    const titleInput = screen.getByLabelText(/Project title/i)
    await user.clear(titleInput)
    await user.type(titleInput, 'Updated Brief')
    expect(screen.getByText('Edited copy')).toBeInTheDocument()

    const copySpy = vi.spyOn(navigator.clipboard, 'writeText')
    await user.click(screen.getByRole('button', { name: /Copy complete brief/i }))
    await waitFor(() => {
      expect(copySpy).toHaveBeenCalledWith(expect.stringContaining('Updated Brief'))
    })

    // Checklist interaction
    await user.click(within(workspaceNav).getByRole('button', { name: /Checklist/i }))
    const checkbox = screen.getByRole('checkbox', {
      name: /Mark Confirm payment provider complete/i,
    })
    await user.click(checkbox)
    expect(checkbox).toBeChecked()

    // Real session brief appears under My Briefs (no fake data)
    const dashboardNav = screen.getByRole('navigation', {
      name: /Dashboard navigation/i,
    })
    await user.click(within(dashboardNav).getByRole('link', { name: /My Briefs/i }))
    expect(await screen.findByText('E-Commerce Website Brief')).toBeInTheDocument()
  })

  it('opens Email Client modal, connects Gmail, validates recipient, generates, edits, regenerates, confirms send, and handles mailto fallback', async () => {
    const user = userEvent.setup()
    mockState.currentUser = MOCK_USER
    let oauthConfigured = true
    let gmailConnected = true
    let shouldFailSend = false
    let draftCounter = 0
    let generateCount = 0

    const makeDraft = (overrides: Record<string, unknown> = {}) => {
      draftCounter += 1
      return {
        id: `draft-${draftCounter}`,
        conversation_id: 'conv-1',
        recipient_email: 'client@company.com',
        subject: `Clarification questions #${generateCount}`,
        body: 'Hi,\n\n1. Which payment provider do you prefer?\n\nBest regards,\nAlex',
        status: 'draft',
        created_at: '2026-12-30T00:00:00Z',
        updated_at: '2026-12-30T00:00:00Z',
        sent_at: null,
        ...overrides,
      }
    }

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input)
      if (url.endsWith('/api/analyze')) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            ...MOCK_API_RESPONSE,
            conversation_id: 'conv-1',
            conversation_title: 'E-Commerce Website Brief',
          }),
        } as Response
      }
      if (url.endsWith('/api/conversations')) {
        return { ok: true, status: 200, json: async () => [] } as Response
      }
      if (url.endsWith('/api/email/oauth/status')) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            oauth_configured: oauthConfigured,
            connected: gmailConnected,
            google_email: gmailConnected ? 'alex@gmail.com' : null,
          }),
        } as Response
      }
      if (url.includes('/api/email/oauth/connect')) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            authorization_url: 'https://accounts.google.com/o/oauth2/v2/auth?state=test',
          }),
        } as Response
      }
      if (url.endsWith('/api/email/oauth/disconnect')) {
        gmailConnected = false
        return { ok: true, status: 204, json: async () => ({}) } as Response
      }
      if (url.includes('/api/email/drafts/conv-1')) {
        return { ok: true, status: 200, json: async () => [] } as Response
      }
      if (url.endsWith('/api/email/generate')) {
        generateCount += 1
        return { ok: true, status: 201, json: async () => makeDraft() } as Response
      }
      if (url.includes('/api/email/drafts/draft-') && init?.method === 'PATCH') {
        const body = JSON.parse(String(init.body))
        return {
          ok: true,
          status: 200,
          json: async () =>
            makeDraft({
              id: url.split('/').pop(),
              subject: body.subject,
              body: body.body,
            }),
        } as Response
      }
      if (url.endsWith('/api/email/send')) {
        if (shouldFailSend) {
          return {
            ok: false,
            status: 502,
            json: async () => ({
              error: { code: 'email_send_failed', message: 'Gmail API delivery failed.' },
            }),
          } as Response
        }
        const body = JSON.parse(String(init?.body))
        return {
          ok: true,
          status: 200,
          json: async () =>
            makeDraft({
              id: body.draft_id,
              subject: body.subject,
              body: body.body,
              status: 'sent',
              sent_at: '2026-12-30T00:05:00Z',
            }),
        } as Response
      }
      return { ok: true, status: 200, json: async () => ({}) } as Response
    })

    renderApp(['/dashboard/new?gmail=connected'])
    expect(
      await screen.findByText(/Gmail account connected/i),
    ).toBeInTheDocument()

    const textarea = await screen.findByLabelText(/Client project request/i)
    await user.type(textarea, MOCK_API_RESPONSE.original_request)
    await user.click(screen.getByRole('button', { name: /Analyse request/i }))
    await screen.findByText(/Completeness: 48\/100/i)

    // 1. Email Client button appears after analysis and shows connected Gmail
    const emailBtn = screen.getByRole('button', { name: /Email Client/i })
    await user.click(emailBtn)
    const dialog = screen.getByRole('dialog')
    expect(await within(dialog).findByText(/alex@gmail\.com/i)).toBeInTheDocument()
    expect(within(dialog).getByRole('button', { name: /Disconnect Gmail/i })).toBeInTheDocument()

    // 2. Recipient email validation
    await user.type(
      within(dialog).getByLabelText(/Client email address/i),
      'invalid-email',
    )
    await user.click(within(dialog).getByRole('button', { name: /Generate Email/i }))
    expect(
      await within(dialog).findByText(/valid client email address/i),
    ).toBeInTheDocument()

    // 3. Generate draft
    const emailInput = within(dialog).getByLabelText(/Client email address/i)
    await user.clear(emailInput)
    await user.type(emailInput, 'client@company.com')
    await user.click(within(dialog).getByRole('button', { name: /Generate Email/i }))
    expect(
      await within(dialog).findByText('Clarification questions #1'),
    ).toBeInTheDocument()

    // 4. Edit subject & body
    await user.click(within(dialog).getByRole('button', { name: /Edit Email/i }))
    const subjInput = within(dialog).getByLabelText(/Subject/i)
    await user.clear(subjInput)
    await user.type(subjInput, 'Updated Clarification Subject')
    await user.click(within(dialog).getByRole('button', { name: /Save Draft/i }))
    expect(
      await within(dialog).findByText('Updated Clarification Subject'),
    ).toBeInTheDocument()

    // 5. Regenerate draft
    await user.click(within(dialog).getByRole('button', { name: /Regenerate Draft/i }))
    expect(
      await within(dialog).findByText('Clarification questions #2'),
    ).toBeInTheDocument()

    // 6. Send failure does NOT show false success and preserves draft
    shouldFailSend = true
    await user.click(within(dialog).getByRole('button', { name: /^Send Email$/i }))
    expect(
      await within(dialog).findByText(/Send from alex@gmail\.com to client@company\.com\?/i),
    ).toBeInTheDocument()
    await user.click(within(dialog).getByRole('button', { name: /Yes, Send Email/i }))
    expect(await within(dialog).findByText(/Gmail API delivery failed/i)).toBeInTheDocument()
    expect(within(dialog).getByText('Failed')).toBeInTheDocument()
    expect(within(dialog).getByText('Clarification questions #2')).toBeInTheDocument()

    // 7. Successful send updates status to Sent after explicit approval
    shouldFailSend = false
    await user.click(within(dialog).getByRole('button', { name: /^Send Email$/i }))
    await user.click(within(dialog).getByRole('button', { name: /Yes, Send Email/i }))
    expect(
      await within(dialog).findByText(/Email sent from alex@gmail\.com to client@company\.com/i),
    ).toBeInTheDocument()
    expect(within(dialog).getByText('Sent')).toBeInTheDocument()

    // 8. Disconnected state shows Connect Gmail, hides Send Email, and preserves mailto fallback
    gmailConnected = false
    oauthConfigured = true
    await user.click(within(dialog).getByRole('button', { name: /Close email composer/i }))
    await user.click(screen.getByRole('button', { name: /Email Client/i }))
    const reopenedDialog = screen.getByRole('dialog')
    expect(
      await within(reopenedDialog).findByRole('button', { name: /Connect Gmail/i }),
    ).toBeInTheDocument()
    expect(
      within(reopenedDialog).queryByRole('button', { name: /^Send Email$/i }),
    ).not.toBeInTheDocument()

    const openSpy = vi.spyOn(window, 'open').mockImplementation(() => null)
    await user.click(
      within(reopenedDialog).getByRole('button', {
        name: /Open in Mail App/i,
      }),
    )
    expect(openSpy).toHaveBeenCalledWith(
      expect.stringContaining('mailto:client%40company.com'),
      '_blank',
      'noopener,noreferrer',
    )
  })

  it('generates Final Project Report, updates checklist & clarification answer, regenerates v2, and downloads PDF', async () => {
    const user = userEvent.setup()
    mockState.currentUser = MOCK_USER
    let reportVersion = 0
    let checklistStatus = 'pending'
    let answeredText: string | null = null

    const makeReport = () => {
      const completed = checklistStatus === 'completed' ? 1 : 0
      return {
        id: `rep-${reportVersion}`,
        conversation_id: 'conv-1',
        version: reportVersion,
        title: 'E-Commerce Website Brief',
        source_message_count: 2,
        created_at: '2026-12-30T07:00:00Z',
        updated_at: '2026-12-30T07:00:00Z',
        report: {
          project_name: 'E-Commerce Website Brief',
          generated_at: '2026-12-30T07:00:00Z',
          version: reportVersion,
          readiness: 'Needs Clarification',
          completeness_score: 48,
          completeness_notes: 'Evaluated across applicable categories.',
          conversation_analysis: {
            total_messages: 2,
            user_messages: 1,
            assistant_messages: 1,
            original_request: MOCK_API_RESPONSE.original_request,
            conversation_highlights: ['Initial request captured.'],
            confirmed_requirements: [],
            unclear_requirements: [],
            missing_information: [],
            completed_work: [],
            pending_work: [],
            confirmed_decisions: [],
            unresolved_decisions: [
              {
                id: 'dec-1',
                source_key: 'dec:payments',
                topic: 'Payments',
                statement: 'Payment provider not selected',
                status: 'unresolved',
                evidence: null,
                decided_by: null,
                history: [{ timestamp: '2026-12-30T07:00:00Z', status: 'unresolved', statement: 'Payment provider not selected', source: 'Analysis #2' }],
                updated_at: '2026-12-30T07:00:00Z',
              },
            ],
          },
          project_overview: {
            project_name: 'E-Commerce Website Brief',
            project_type: 'E-Commerce',
            description: 'Build an online store with login and payment functionality.',
            problem_statement: 'Need online store.',
            objectives: ['Launch storefront'],
            target_users: ['To Be Confirmed'],
            main_functionalities: ['Login', 'Payments'],
            user_roles: ['To Be Confirmed'],
            project_modules: ['Payments'],
            expected_deliverables: ['Responsive storefront'],
            technical_requirements: ['To Be Confirmed'],
            constraints: ['To Be Confirmed'],
            dependencies: ['To Be Confirmed'],
            assumptions: ['No unstated vendor assumed.'],
            out_of_scope_items: ['To Be Confirmed'],
          },
          requirements_breakdown: [
            {
              id: 'req-001',
              name: 'Payment functionality',
              description: 'Online checkout required.',
              category: 'Functional (Payments)',
              priority: 'high',
              status: 'confirmed',
              evidence: 'payment functionality',
              remaining_clarification: 'None — confirmed',
            },
          ],
          project_scope: {
            must_be_built: ['Payment functionality'],
            explicitly_included: ['Payment functionality'],
            explicitly_excluded: ['To Be Confirmed'],
            needs_client_approval: ['None currently flagged'],
            not_yet_decided: ['Payment provider'],
            confirmed_scope: ['Payment functionality'],
            proposed_scope: ['None'],
          },
          development_roadmap: {
            timeline_status: 'To Be Confirmed',
            phases: ['Requirement Finalization'],
            tasks: [],
          },
          checklist: {
            progress: {
              total_tasks: 1,
              completed_tasks: completed,
              in_progress_tasks: 0,
              pending_tasks: completed ? 0 : 1,
              blocked_tasks: 0,
              completion_percentage: completed ? 100 : 0,
            },
            items: [
              {
                id: 'chk-item-1',
                source_key: 'chk:pay',
                title: 'Confirm payment provider',
                description: 'Decide Stripe vs PayPal',
                category: 'Payments',
                phase: 'Requirement Finalization',
                priority: 'high',
                status: checklistStatus,
                completion_source: null,
                sort_order: 0,
                updated_at: '2026-12-30T07:00:00Z',
              },
            ],
          },
          client_clarification: {
            answered: answeredText
              ? [
                  {
                    id: 'clar-1',
                    question_id: 'q-001',
                    question_text: 'Which payment provider should be integrated?',
                    category: 'Payments',
                    priority: 'high',
                    status: 'answered',
                    answer_text: answeredText,
                    source: 'Manual entry',
                    updated_at: '2026-12-30T07:00:00Z',
                  },
                ]
              : [],
            unanswered: answeredText
              ? []
              : [
                  {
                    id: 'clar-1',
                    question_id: 'q-001',
                    question_text: 'Which payment provider should be integrated?',
                    category: 'Payments',
                    priority: 'high',
                    status: 'unanswered',
                    answer_text: null,
                    source: 'AI Analysis',
                    updated_at: '2026-12-30T07:00:00Z',
                  },
                ],
            needs_more_info: [],
            pending_approval: [],
            email_communications_summary: [],
          },
          risks_and_dependencies: {
            identified_risks: [],
            possible_risks: [],
            dependencies: ['To Be Confirmed'],
          },
          final_project_brief: {
            project_overview: 'Build an online store.',
            objectives: ['Launch storefront'],
            confirmed_scope: ['Payment functionality'],
            features: ['Payment functionality'],
            modules: ['Payments'],
            deliverables: ['Responsive storefront'],
            technical_requirements: ['To Be Confirmed'],
            constraints: ['To Be Confirmed'],
            acceptance_criteria: ['To Be Confirmed'],
            unresolved_decisions: ['Payment provider not selected'],
            timeline: 'To Be Confirmed',
            responsibilities_client: ['To Be Confirmed'],
            responsibilities_team: ['To Be Confirmed'],
          },
          next_actions: ['Collect client payment provider decision.'],
          data_warnings: [],
        },
      }
    }

    const createObjectUrlSpy = vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:mock-pdf')
    const revokeObjectUrlSpy = vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => {})

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input)
      if (url.endsWith('/api/analyze')) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            ...MOCK_API_RESPONSE,
            conversation_id: 'conv-1',
            conversation_title: 'E-Commerce Website Brief',
          }),
        } as Response
      }
      if (url.endsWith('/api/conversations')) {
        return { ok: true, status: 200, json: async () => [] } as Response
      }
      if (url.endsWith('/api/reports/conversations/conv-1/latest')) {
        if (reportVersion === 0) return { ok: false, status: 404, json: async () => ({ error: { message: 'None' } }) } as Response
        return { ok: true, status: 200, json: async () => makeReport() } as Response
      }
      if (url.endsWith('/api/reports/conversations/conv-1/versions')) {
        return {
          ok: true,
          status: 200,
          json: async () =>
            reportVersion > 0
              ? [{ id: `rep-${reportVersion}`, version: reportVersion, title: 'E-Commerce Website Brief', source_message_count: 2, created_at: '2026-12-30T07:00:00Z' }]
              : [],
        } as Response
      }
      if (url.endsWith('/api/reports/conversations/conv-1/generate')) {
        reportVersion += 1
        return { ok: true, status: 201, json: async () => makeReport() } as Response
      }
      if (url.endsWith('/api/reports/checklist/chk-item-1') && init?.method === 'PATCH') {
        const body = JSON.parse(String(init.body))
        checklistStatus = body.status
        return { ok: true, status: 200, json: async () => makeReport().report.checklist.items[0] } as Response
      }
      if (url.endsWith('/api/reports/clarifications/clar-1') && init?.method === 'PATCH') {
        const body = JSON.parse(String(init.body))
        answeredText = body.answer_text
        return { ok: true, status: 200, json: async () => makeReport().report.client_clarification.answered[0] } as Response
      }
      if (url.includes('/api/reports/rep-') && url.endsWith('/pdf')) {
        return {
          ok: true,
          status: 200,
          headers: new Headers({ 'Content-Disposition': 'attachment; filename="ecommerce-v2.pdf"' }),
          blob: async () => new Blob(['%PDF-1.4 mock'], { type: 'application/pdf' }),
        } as Response
      }
      if (url.includes('/api/reports/rep-')) {
        return { ok: true, status: 200, json: async () => makeReport() } as Response
      }
      return { ok: true, status: 200, json: async () => ({}) } as Response
    })

    renderApp(['/dashboard/new'])
    const textarea = await screen.findByLabelText(/Client project request/i)
    await user.type(textarea, MOCK_API_RESPONSE.original_request)
    await user.click(screen.getByRole('button', { name: /Analyse request/i }))
    await screen.findByText(/Completeness: 48\/100/i)

    const workspaceNav = screen.getByRole('navigation', {
      name: /Workspace sections/i,
    })
    await user.click(within(workspaceNav).getByRole('button', { name: /Final report/i }))
    await user.click(await screen.findByRole('button', { name: /Generate Final Project Report/i }))
    expect(
      await screen.findByText(/Generated Project Report Version 1/i),
    ).toBeInTheDocument()

    // Update checklist status to completed
    await user.selectOptions(
      screen.getByLabelText(/Status for Confirm payment provider/i),
      'completed',
    )
    expect(await screen.findByText('100.0%')).toBeInTheDocument()

    // Record clarification answer
    await user.click(screen.getByRole('button', { name: /Record Answer/i }))
    await user.type(
      screen.getByLabelText(/Answer for Which payment provider/i),
      'Stripe',
    )
    await user.click(screen.getByRole('button', { name: /Save Answer/i }))
    expect(await screen.findByText(/Answered Questions \(1\)/i)).toBeInTheDocument()

    // Regenerate v2 and download PDF
    await user.click(screen.getByRole('button', { name: /Regenerate Report/i }))
    expect(await screen.findByText(/Generated Project Report Version 2/i)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: /Download Complete Project Report \(PDF\)/i }))
    await waitFor(() => {
      expect(createObjectUrlSpy).toHaveBeenCalledTimes(1)
    })
    createObjectUrlSpy.mockRestore()
    revokeObjectUrlSpy.mockRestore()
  })

  it('switches to Upload Audio mode, transcribes, allows editing transcript & clean request, and runs existing analysis pipeline', async () => {
    const user = userEvent.setup()
    mockState.currentUser = MOCK_USER
    let capturedAnalyzeBody: Record<string, unknown> | null = null

    const createObjectUrlSpy = vi
      .spyOn(URL, 'createObjectURL')
      .mockReturnValue('blob:mock-audio')
    const revokeObjectUrlSpy = vi
      .spyOn(URL, 'revokeObjectURL')
      .mockImplementation(() => {})

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input)
      if (url.endsWith('/api/conversations')) {
        return { ok: true, status: 200, json: async () => [] } as Response
      }
      if (url.endsWith('/api/audio/transcribe')) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            transcript: 'Client bol raha tha ki e-commerce website aur payment chahiye.',
            detected_language: 'Hinglish',
            duration_seconds: 18,
            speech_detected: true,
            quality_notes: null,
            model: 'gemini-3.5-flash-lite',
            status: 'completed',
            filename: 'client-call.mp3',
            mime_type: 'audio/mp3',
            size_bytes: 128,
            transfer_mode: 'inline',
          }),
        } as Response
      }
      if (url.endsWith('/api/audio/clean-request')) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            clean_project_request:
              'Build a modern e-commerce website with login and payment functionality.',
            model: 'gemini-3.5-flash-lite',
          }),
        } as Response
      }
      if (url.endsWith('/api/analyze')) {
        capturedAnalyzeBody = JSON.parse(String(init?.body))
        return {
          ok: true,
          status: 200,
          json: async () => ({
            ...MOCK_API_RESPONSE,
            conversation_id: 'conv-audio-1',
            conversation_title: 'E-Commerce Website Brief',
          }),
        } as Response
      }
      return { ok: true, status: 200, json: async () => ({}) } as Response
    })

    renderApp(['/dashboard/new'])
    await user.click(await screen.findByRole('tab', { name: /Upload Audio Recording/i }))

    // Consent notice visible
    expect(
      screen.getByText(/Only upload recordings that you have permission or consent to use/i),
    ).toBeInTheDocument()

    // Upload valid mp3 file
    const fileInput = screen.getByLabelText(/Upload audio file/i) as HTMLInputElement
    const file = new File(['ID3mockdata'], 'client-call.mp3', { type: 'audio/mpeg' })
    await user.upload(fileInput, file)
    expect(await screen.findByText('client-call.mp3')).toBeInTheDocument()

    // Transcribe
    await user.click(screen.getByRole('button', { name: /Transcribe recording/i }))
    expect(
      await screen.findByText(/Review & edit transcript/i),
    ).toBeInTheDocument()
    expect(screen.getByText('Hinglish')).toBeInTheDocument()

    // Edit transcript before continuing (must not auto-start analysis)
    await user.click(screen.getByRole('button', { name: /Edit Transcript/i }))
    const transcriptBox = screen.getByLabelText(/Transcribed speech/i)
    await user.type(transcriptBox, ' Admin panel bhi chahiye.')
    await user.click(screen.getByRole('button', { name: /Use This Transcript/i }))

    // Review clean project request & edit before Approve and Analyze
    expect(
      await screen.findByText(/Approve clean project request/i),
    ).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: /Edit Project Request/i }))
    const cleanBox = screen.getByLabelText(/Clean project request/i)
    await user.type(cleanBox, ' Include admin panel.')

    await user.click(screen.getByRole('button', { name: /Approve and Analyze/i }))
    expect(await screen.findByText(/Completeness: 48\/100/i)).toBeInTheDocument()
    expect(capturedAnalyzeBody).not.toBeNull()
    expect(capturedAnalyzeBody?.['input_source']).toBe('audio')
    expect(String(capturedAnalyzeBody?.['project_request'])).toContain('Include admin panel.')

    createObjectUrlSpy.mockRestore()
    revokeObjectUrlSpy.mockRestore()
  })
})
