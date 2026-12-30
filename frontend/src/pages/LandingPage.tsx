import { useEffect } from 'react'
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  CheckSquare,
  FileEdit,
  HelpCircle,
  MessageSquareWarning,
  Quote,
  ShieldAlert,
} from 'lucide-react'
import { Badge } from '../components/common/Badge'
import { Button } from '../components/common/Button'
import { Logo } from '../components/common/Logo'
import { Header } from '../components/layout/Header'
import { useAuth } from '../contexts/AuthContext'

interface LandingPageProps {
  onLogin: () => void
  onGetStarted: () => void
  onOpenSample: () => void
}

const workflowSteps = [
  {
    step: '01',
    title: 'Paste the raw request',
    description:
      'Drop in a messy client email, Slack summary, or discovery call note with zero formatting.',
  },
  {
    step: '02',
    title: 'Surface gaps & risks',
    description:
      'Separate confirmed scope from unclear requirements, vague wording, missing decisions, and scope risks.',
  },
  {
    step: '03',
    title: 'Edit the project brief',
    description:
      'Refine deliverables, constraints, responsibilities, deadlines, and open decisions in one document.',
  },
  {
    step: '04',
    title: 'Clarify before kickoff',
    description:
      'Copy prioritized client questions and track pre-kickoff checklist items before committing.',
  },
]

const featureItems = [
  {
    icon: CheckCircle2,
    title: 'Confirmed vs. unclear scope',
    description:
      'Keep what is explicitly agreed distinct from items that still need stakeholder confirmation.',
  },
  {
    icon: MessageSquareWarning,
    title: 'Vague term detection',
    description:
      'Flag phrases like "modern," "ASAP," or "near real-time" that commonly cause rework later.',
  },
  {
    icon: Quote,
    title: 'Direct evidence quotes',
    description:
      'Trace every requirement and risk back to the exact sentence written by the client.',
  },
  {
    icon: ShieldAlert,
    title: 'Scope & delivery risks',
    description:
      'Spot technical dependencies, compliance boundaries, and deadline bottlenecks early.',
  },
  {
    icon: FileEdit,
    title: 'Editable project brief',
    description:
      'Adjust overview, deliverables, responsibilities, and timelines, then copy clean Markdown.',
  },
  {
    icon: CheckSquare,
    title: 'Questions & kickoff checklist',
    description:
      'Share prioritized clarifying questions and check off prerequisites before starting work.',
  },
]

export function LandingPage({
  onLogin,
  onGetStarted,
  onOpenSample,
}: LandingPageProps) {
  const { clearSignedOutRedirect } = useAuth()

  useEffect(() => {
    clearSignedOutRedirect()
  }, [clearSignedOutRedirect])

  return (
    <div className="min-h-screen bg-white text-slate-900">
      <Header
        mode="landing"
        onNavigateHome={() => window.scrollTo({ top: 0, behavior: 'smooth' })}
        onLogin={onLogin}
        onGetStarted={onGetStarted}
      />

      <main>
        {/* Hero */}
        <section className="border-b border-slate-200 bg-white">
          <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-24 lg:px-8">
            <div className="mx-auto max-w-3xl text-center">
              <div className="mb-5 flex justify-center">
                <Badge variant="blue">Evidence-verified project brief workspace</Badge>
              </div>
              <h1 className="text-3xl font-bold tracking-tight text-slate-900 sm:text-5xl sm:leading-[1.12]">
                Turn unstructured client requests into clear, editable project briefs
              </h1>
              <p className="mx-auto mt-5 max-w-2xl text-base leading-relaxed text-slate-600 sm:text-lg">
                Prompt2Plan helps freelancers, agencies, and product teams review raw client messages, catch hidden scope gaps early, and prepare structured briefs before writing a single estimate.
              </p>
              <div className="mt-8 flex flex-col items-center justify-center gap-3 sm:flex-row">
                <Button
                  size="lg"
                  onClick={onGetStarted}
                  className="w-full sm:w-auto"
                >
                  Get Started
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Button>
                <Button
                  variant="secondary"
                  size="lg"
                  onClick={onOpenSample}
                  className="w-full sm:w-auto"
                >
                  Login to workspace
                </Button>
              </div>
              <p className="mt-4 text-xs text-slate-500">
                Powered by live AI analysis with strict verbatim evidence verification.
              </p>
            </div>
          </div>
        </section>

        {/* Workflow */}
        <section id="workflow" className="border-b border-slate-200 bg-slate-50/60">
          <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:px-8">
            <div className="max-w-2xl">
              <p className="text-xs font-semibold tracking-wider text-blue-600 uppercase">
                Example workflow
              </p>
              <h2 className="mt-2 text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">
                From messy inbox to kickoff-ready brief
              </h2>
              <p className="mt-2 text-sm leading-relaxed text-slate-600">
                A repeatable four-step workflow designed to eliminate guesswork before scoping or development begins.
              </p>
            </div>

            <div className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
              {workflowSteps.map((item) => (
                <div
                  key={item.step}
                  className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs"
                >
                  <span className="inline-flex h-7 items-center rounded-md border border-blue-200 bg-blue-50 px-2 text-xs font-semibold text-blue-700 tabular-nums">
                    {item.step}
                  </span>
                  <h3 className="mt-4 text-sm font-semibold text-slate-900">
                    {item.title}
                  </h3>
                  <p className="mt-1.5 text-sm leading-relaxed text-slate-600">
                    {item.description}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* Features */}
        <section id="features" className="border-b border-slate-200 bg-white">
          <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:px-8">
            <div className="max-w-2xl">
              <p className="text-xs font-semibold tracking-wider text-blue-600 uppercase">
                What you get
              </p>
              <h2 className="mt-2 text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">
                Built for calm, thorough project scoping
              </h2>
              <p className="mt-2 text-sm leading-relaxed text-slate-600">
                Every view keeps requirements, risks, and client follow-ups organized so nothing falls through the cracks.
              </p>
            </div>

            <div className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
              {featureItems.map((feature) => {
                const Icon = feature.icon
                return (
                  <div
                    key={feature.title}
                    className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs"
                  >
                    <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 bg-slate-50 text-blue-600">
                      <Icon className="h-4 w-4" aria-hidden="true" />
                    </div>
                    <h3 className="mt-4 text-sm font-semibold text-slate-900">
                      {feature.title}
                    </h3>
                    <p className="mt-1.5 text-sm leading-relaxed text-slate-600">
                      {feature.description}
                    </p>
                  </div>
                )
              })}
            </div>
          </div>
        </section>

        {/* Sample Preview */}
        <section id="preview" className="bg-slate-50/60">
          <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:px-8">
            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs sm:p-8">
              <div className="flex flex-col gap-4 border-b border-slate-100 pb-6 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <Badge variant="neutral">Example output illustration</Badge>
                  <h2 className="mt-2 text-xl font-semibold tracking-tight text-slate-900">
                    Northstar Customer Portal Redesign
                  </h2>
                  <p className="mt-1 text-sm text-slate-600">
                    See how a short client email maps into verified requirements, flagged ambiguities, and client questions.
                  </p>
                </div>
                <Button onClick={onOpenSample} className="shrink-0">
                  Run with example
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Button>
              </div>

              <div className="mt-6 grid gap-4 md:grid-cols-3">
                <div className="rounded-lg border border-slate-200 bg-slate-50/60 p-4">
                  <div className="flex items-center gap-2 text-xs font-semibold text-emerald-700">
                    <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                    Confirmed requirement
                  </div>
                  <p className="mt-2 text-sm font-medium text-slate-900">
                    12-month PDF invoice downloads
                  </p>
                  <p className="mt-1.5 text-xs text-slate-500 italic">
                    &ldquo;download PDF invoices from the past 12 months&rdquo;
                  </p>
                </div>

                <div className="rounded-lg border border-amber-200 bg-amber-50/40 p-4">
                  <div className="flex items-center gap-2 text-xs font-semibold text-amber-800">
                    <AlertTriangle className="h-4 w-4" aria-hidden="true" />
                    Unclear / vague term
                  </div>
                  <p className="mt-2 text-sm font-medium text-slate-900">
                    &ldquo;SSO at some point&rdquo;
                  </p>
                  <p className="mt-1.5 text-xs text-slate-600">
                    Clarify whether enterprise SSO belongs in Phase 1 or Phase 2 before estimating.
                  </p>
                </div>

                <div className="rounded-lg border border-blue-200 bg-blue-50/40 p-4">
                  <div className="flex items-center gap-2 text-xs font-semibold text-blue-700">
                    <HelpCircle className="h-4 w-4" aria-hidden="true" />
                    High-priority client question
                  </div>
                  <p className="mt-2 text-sm font-medium text-slate-900">
                    Exact Q3 trade show deadline?
                  </p>
                  <p className="mt-1.5 text-xs text-slate-600">
                    Needed to set a realistic feature-freeze and soft-launch window.
                  </p>
                </div>
              </div>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-4 px-4 py-8 text-xs text-slate-500 sm:flex-row sm:px-6 lg:px-8">
          <Logo />
          <p>Prompt2Plan — Evidence-verified project briefs from unstructured client requests.</p>
        </div>
      </footer>
    </div>
  )
}
