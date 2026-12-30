import type { ExampleRequest } from '../types/brief'

export const EXAMPLE_REQUESTS: ExampleRequest[] = [
  {
    id: 'portal-redesign',
    title: 'Customer Portal Redesign',
    clientName: 'Northstar Logistics',
    category: 'Web Application',
    shortDescription:
      'Email requesting a faster, modern B2B shipment portal with SSO and invoice downloads.',
    rawText: `Hi team,

We need to redesign our customer shipment portal because clients keep complaining that it feels outdated and slow on mobile. Ideally it should look clean and modern like the tools they already use.

Customers must be able to track active shipments, download PDF invoices from the past 12 months, and manage team members on their account. Our enterprise clients also asked for SSO at some point.

We're hoping to launch sometime before the Q3 trade show, and we'd prefer not to rebuild the whole backend if we can avoid it. Oh, and our ops team should be able to post service alerts quickly without calling engineering.

Let us know what you need from us to get started ASAP.

Best,
Hannah Mercer
Operations Director, Northstar Logistics`,
  },
  {
    id: 'bakery-ordering',
    title: 'Online Ordering & Local Delivery',
    clientName: 'Alder Street Bakery',
    category: 'E-Commerce',
    shortDescription:
      'Short note asking for pre-orders, pickup slots, and local delivery before holidays.',
    rawText: `Hey! We want a simple website where regulars can order sourdough loaves, pastries, and holiday boxes ahead of time. Right now everything happens over Instagram DMs and spreadsheets and it's getting overwhelming.

People should pick either in-store pickup or local delivery, pay online, and get a confirmation message. We'll probably want some kind of cutoff time so bakers know how much dough to prep the night before. Maybe loyalty perks later if it's easy.

We already have a logo and some decent phone photos of the breads. Budget is tight so we'd like to keep things lean and go live within about six weeks before the fall rush.

Thanks,
Devon Patel
Co-owner, Alder Street Bakery`,
  },
  {
    id: 'analytics-onboarding',
    title: 'B2B Analytics Dashboard MVP',
    clientName: 'Clearline Health',
    category: 'SaaS Product',
    shortDescription:
      'Slack summary outlining a clinic reporting dashboard with role permissions and CSV exports.',
    rawText: `From our intro call notes:

Clearline wants a self-serve dashboard where clinic managers can monitor weekly appointment volume, no-show rates, and clinician utilization across locations. Right now analysts pull CSVs manually every Friday.

Requirements mentioned:
- Multi-location switcher for regional directors
- Export current view to CSV and maybe PDF for board meetings
- Role-based access so front-desk staff only see their own clinic
- "Near real-time" updates from their existing scheduling system

Compliance came up briefly (HIPAA concerns if patient names ever show up — probably keep it aggregated only, need to confirm). They want an executive preview in 5 weeks and full rollout shortly after. Data team says API docs are "mostly ready."`,
  },
]
