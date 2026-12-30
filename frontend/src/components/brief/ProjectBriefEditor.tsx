import { useState, type FormEvent } from 'react'
import { Calendar, Check, Copy, Plus, RotateCcw, Trash2 } from 'lucide-react'
import { useClipboard } from '../../hooks/useClipboard'
import type { ChecklistItem, ProjectBrief } from '../../types/brief'
import { cn } from '../../utils/cn'
import { formatBriefAsMarkdown } from '../../utils/formatBrief'
import { Badge } from '../common/Badge'
import { Button } from '../common/Button'
import { Card } from '../common/Card'
import { SectionHeader } from '../common/SectionHeader'
import { ClientQuestions } from './ClientQuestions'
import { EditableListSection } from './EditableListSection'

interface ProjectBriefEditorProps {
  brief: ProjectBrief
  checklistItems: ChecklistItem[]
  onChange: (updater: ProjectBrief | ((prev: ProjectBrief) => ProjectBrief)) => void
  onResetToOriginal: () => void
  hasUnsavedChanges: boolean
  lastSavedLabel: string | null
}

export function ProjectBriefEditor({
  brief,
  checklistItems,
  onChange,
  onResetToOriginal,
  hasUnsavedChanges,
  lastSavedLabel,
}: ProjectBriefEditorProps) {
  const { copiedId, copyText } = useClipboard()
  const [newDecision, setNewDecision] = useState('')
  const [newSectionTitle, setNewSectionTitle] = useState('')
  const [newSectionContent, setNewSectionContent] = useState('')

  const handleCopyMarkdown = () => {
    void copyText(formatBriefAsMarkdown(brief, checklistItems), 'brief-md')
  }

  const handleToggleDecision = (id: string) => {
    onChange((prev) => ({
      ...prev,
      unresolvedDecisions: prev.unresolvedDecisions.map((item) =>
        item.id === id ? { ...item, resolved: !item.resolved } : item,
      ),
    }))
  }

  const handleUpdateDecision = (id: string, text: string) => {
    onChange((prev) => ({
      ...prev,
      unresolvedDecisions: prev.unresolvedDecisions.map((item) =>
        item.id === id ? { ...item, text } : item,
      ),
    }))
  }

  const handleRemoveDecision = (id: string) => {
    onChange((prev) => ({
      ...prev,
      unresolvedDecisions: prev.unresolvedDecisions.filter(
        (item) => item.id !== id,
      ),
    }))
  }

  const handleAddDecision = (e: FormEvent) => {
    e.preventDefault()
    const trimmed = newDecision.trim()
    if (!trimmed) return
    onChange((prev) => ({
      ...prev,
      unresolvedDecisions: [
        ...prev.unresolvedDecisions,
        { id: `ud-${Date.now()}`, text: trimmed, resolved: false },
      ],
    }))
    setNewDecision('')
  }

  const handleAddCustomSection = (e: FormEvent) => {
    e.preventDefault()
    const title = newSectionTitle.trim()
    if (!title) return
    onChange((prev) => ({
      ...prev,
      customSections: [
        ...prev.customSections,
        {
          id: `sec-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
          title,
          content: newSectionContent.trim(),
        },
      ],
    }))
    setNewSectionTitle('')
    setNewSectionContent('')
  }

  const handleUpdateCustomSection = (
    id: string,
    patch: { title?: string; content?: string },
  ) => {
    onChange((prev) => ({
      ...prev,
      customSections: prev.customSections.map((section) =>
        section.id === id ? { ...section, ...patch } : section,
      ),
    }))
  }

  const handleRemoveCustomSection = (id: string) => {
    onChange((prev) => ({
      ...prev,
      customSections: prev.customSections.filter((section) => section.id !== id),
    }))
  }

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Project brief editor"
        description="Edits are stored separately in local React state and never modify the original analysis findings."
        badge={
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant={hasUnsavedChanges ? 'warning' : 'success'}>
              {hasUnsavedChanges ? 'Edited copy' : 'Matches original'}
            </Badge>
            {lastSavedLabel && (
              <span className="text-xs text-slate-500">{lastSavedLabel}</span>
            )}
          </div>
        }
        action={
          <div className="flex flex-wrap gap-2">
            {hasUnsavedChanges && (
              <Button variant="secondary" size="sm" onClick={onResetToOriginal}>
                <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                Reset to original
              </Button>
            )}
            <Button onClick={handleCopyMarkdown} size="sm">
              {copiedId === 'brief-md' ? (
                <>
                  <Check className="h-3.5 w-3.5" aria-hidden="true" />
                  Copied complete brief
                </>
              ) : (
                <>
                  <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                  Copy complete brief
                </>
              )}
            </Button>
          </div>
        }
      />

      {/* 1. Project Overview */}
      <Card padding="lg" className="space-y-5">
        <div className="border-b border-slate-100 pb-3">
          <h3 className="text-base font-semibold text-slate-900">
            1. Project overview
          </h3>
          <p className="mt-0.5 text-xs text-slate-500">
            Core project identity and factual summary.
          </p>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-1.5">
            <label
              htmlFor="brief-title"
              className="text-xs font-medium text-slate-700"
            >
              Project title
            </label>
            <input
              id="brief-title"
              type="text"
              value={brief.title}
              onChange={(e) =>
                onChange((prev) => ({ ...prev, title: e.target.value }))
              }
              className="h-9 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm font-medium text-slate-900 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20"
            />
          </div>

          <div className="space-y-1.5">
            <label
              htmlFor="brief-client"
              className="text-xs font-medium text-slate-700"
            >
              Client name
            </label>
            <input
              id="brief-client"
              type="text"
              value={brief.clientName}
              onChange={(e) =>
                onChange((prev) => ({ ...prev, clientName: e.target.value }))
              }
              placeholder="To be confirmed"
              className="h-9 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20"
            />
          </div>
        </div>

        <div className="space-y-1.5">
          <label
            htmlFor="brief-overview"
            className="text-xs font-medium text-slate-700"
          >
            Overview summary
          </label>
          <textarea
            id="brief-overview"
            rows={4}
            value={brief.overview}
            onChange={(e) =>
              onChange((prev) => ({ ...prev, overview: e.target.value }))
            }
            placeholder="To be confirmed"
            className="w-full resize-y rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm leading-relaxed text-slate-800 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20"
          />
        </div>
      </Card>

      {/* 2. Confirmed Requirements, 3. Deliverables, 4. Features, 5. Constraints */}
      <Card padding="lg" className="space-y-7">
        <EditableListSection
          title="2. Confirmed requirements"
          description="Only verified factual requirements stated in the client request."
          items={brief.confirmedRequirements}
          onChange={(confirmedRequirements) =>
            onChange((prev) => ({ ...prev, confirmedRequirements }))
          }
          placeholder="Add a confirmed requirement..."
        />

        <div className="border-t border-slate-100 pt-6">
          <EditableListSection
            title="3. Deliverables"
            description="Concrete outputs the client expects to receive."
            items={brief.deliverables}
            onChange={(deliverables) =>
              onChange((prev) => ({ ...prev, deliverables }))
            }
            placeholder="Add a deliverable..."
          />
        </div>

        <div className="border-t border-slate-100 pt-6">
          <EditableListSection
            title="4. Features"
            description="Confirmed product capabilities included in scope."
            items={brief.features}
            onChange={(features) => onChange((prev) => ({ ...prev, features }))}
            placeholder="Add a confirmed feature..."
          />
        </div>

        <div className="border-t border-slate-100 pt-6">
          <EditableListSection
            title="5. Constraints"
            description="Technical, budget, compliance, or operational boundaries."
            items={brief.constraints}
            onChange={(constraints) =>
              onChange((prev) => ({ ...prev, constraints }))
            }
            placeholder="Add a constraint..."
          />
        </div>
      </Card>

      {/* 6. Responsibilities */}
      <Card padding="lg" className="space-y-5">
        <div className="border-b border-slate-100 pb-3">
          <h3 className="text-base font-semibold text-slate-900">
            6. Responsibilities
          </h3>
          <p className="mt-0.5 text-xs text-slate-500">
            Leave unspecified ownership as &ldquo;To be confirmed&rdquo; until agreed.
          </p>
        </div>

        <div className="grid gap-6 lg:grid-cols-2">
          <EditableListSection
            title="Client responsibilities"
            items={brief.responsibilities.client}
            onChange={(client) =>
              onChange((prev) => ({
                ...prev,
                responsibilities: { ...prev.responsibilities, client },
              }))
            }
            placeholder="Add a client responsibility..."
          />

          <EditableListSection
            title="Delivery team responsibilities"
            items={brief.responsibilities.team}
            onChange={(team) =>
              onChange((prev) => ({
                ...prev,
                responsibilities: { ...prev.responsibilities, team },
              }))
            }
            placeholder="Add a team responsibility..."
          />
        </div>
      </Card>

      {/* 7. Timeline */}
      <Card padding="lg" className="space-y-4">
        <div className="flex items-center gap-2 border-b border-slate-100 pb-3">
          <Calendar className="h-4 w-4 text-blue-600" aria-hidden="true" />
          <h3 className="text-base font-semibold text-slate-900">7. Timeline</h3>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-1.5">
            <label
              htmlFor="brief-deadline"
              className="text-xs font-medium text-slate-700"
            >
              Target deadline / milestone
            </label>
            <input
              id="brief-deadline"
              type="text"
              value={brief.deadline}
              onChange={(e) =>
                onChange((prev) => ({ ...prev, deadline: e.target.value }))
              }
              placeholder="To be confirmed"
              className="h-9 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20"
            />
          </div>

          <div className="space-y-1.5">
            <label
              htmlFor="brief-deadline-notes"
              className="text-xs font-medium text-slate-700"
            >
              Timeline notes
            </label>
            <input
              id="brief-deadline-notes"
              type="text"
              value={brief.deadlineNotes}
              onChange={(e) =>
                onChange((prev) => ({
                  ...prev,
                  deadlineNotes: e.target.value,
                }))
              }
              placeholder="To be confirmed"
              className="h-9 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20"
            />
          </div>
        </div>
      </Card>

      {/* 8. Unresolved Decisions */}
      <Card padding="lg" className="space-y-4">
        <div className="flex items-center justify-between border-b border-slate-100 pb-3">
          <div>
            <h3 className="text-base font-semibold text-slate-900">
              8. Unresolved decisions
            </h3>
            <p className="mt-0.5 text-xs text-slate-500">
              Unclear and missing items stay separated from confirmed facts.
            </p>
          </div>
          <Badge variant="warning">
            {brief.unresolvedDecisions.filter((d) => !d.resolved).length} open
          </Badge>
        </div>

        <ul className="space-y-2">
          {brief.unresolvedDecisions.map((decision) => (
            <li key={decision.id} className="flex items-center gap-2.5">
              <input
                type="checkbox"
                checked={decision.resolved}
                onChange={() => handleToggleDecision(decision.id)}
                aria-label={`Mark decision resolved: ${decision.text}`}
                className="h-4 w-4 shrink-0 cursor-pointer rounded border-slate-300 text-blue-600 focus:ring-blue-600"
              />
              <input
                type="text"
                value={decision.text}
                onChange={(e) =>
                  handleUpdateDecision(decision.id, e.target.value)
                }
                className={cn(
                  'h-9 flex-1 rounded-lg border border-slate-200 bg-white px-3 text-sm focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20',
                  decision.resolved
                    ? 'text-slate-400 line-through'
                    : 'text-slate-800',
                )}
              />
              <button
                type="button"
                onClick={() => handleRemoveDecision(decision.id)}
                className="inline-flex h-9 w-9 shrink-0 cursor-pointer items-center justify-center rounded-lg border border-transparent text-slate-400 hover:border-rose-200 hover:bg-rose-50 hover:text-rose-600"
                aria-label="Remove decision"
              >
                <Trash2 className="h-4 w-4" aria-hidden="true" />
              </button>
            </li>
          ))}
        </ul>

        <form onSubmit={handleAddDecision} className="flex gap-2">
          <input
            type="text"
            value={newDecision}
            onChange={(e) => setNewDecision(e.target.value)}
            placeholder="Add an open decision..."
            className="h-9 flex-1 rounded-lg border border-dashed border-slate-300 bg-slate-50 px-3 text-sm text-slate-800 placeholder:text-slate-400 focus:border-blue-600 focus:bg-white focus:outline-none focus:ring-2 focus:ring-blue-600/20"
          />
          <Button
            type="submit"
            variant="secondary"
            size="md"
            disabled={!newDecision.trim()}
          >
            <Plus className="h-4 w-4" aria-hidden="true" />
            Add
          </Button>
        </form>
      </Card>

      {/* 9. Client Questions */}
      <ClientQuestions
        questions={brief.clientQuestions}
        onChange={(clientQuestions) =>
          onChange((prev) => ({ ...prev, clientQuestions }))
        }
        title="9. Client questions"
        description="Edit wording, adjust priority, or copy individual/all questions."
      />

      {/* 10. Acceptance Criteria */}
      <Card padding="lg">
        <EditableListSection
          title="10. Acceptance criteria"
          description="Measurable sign-off conditions confirming the project meets expectations."
          items={brief.acceptanceCriteria}
          onChange={(acceptanceCriteria) =>
            onChange((prev) => ({ ...prev, acceptanceCriteria }))
          }
          placeholder="Add acceptance criterion (or leave 'To be confirmed')..."
        />
      </Card>

      {/* Custom User-Added Sections */}
      {brief.customSections.map((section) => (
        <Card key={section.id} padding="lg" className="space-y-3">
          <div className="flex items-center gap-2 border-b border-slate-100 pb-3">
            <input
              type="text"
              value={section.title}
              onChange={(e) =>
                handleUpdateCustomSection(section.id, { title: e.target.value })
              }
              aria-label="Custom section title"
              className="h-9 flex-1 rounded-lg border border-transparent bg-transparent px-2 text-base font-semibold text-slate-900 hover:border-slate-200 focus:border-blue-600 focus:bg-white focus:outline-none focus:ring-2 focus:ring-blue-600/20"
            />
            <Button
              variant="danger"
              size="sm"
              onClick={() => handleRemoveCustomSection(section.id)}
            >
              <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
              Remove section
            </Button>
          </div>
          <textarea
            rows={4}
            value={section.content}
            onChange={(e) =>
              handleUpdateCustomSection(section.id, { content: e.target.value })
            }
            placeholder="Write details for this section..."
            aria-label={`Content for ${section.title}`}
            className="w-full resize-y rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm leading-relaxed text-slate-800 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20"
          />
        </Card>
      ))}

      {/* Add Section Form */}
      <Card padding="lg" className="border-dashed bg-slate-50/60">
        <form onSubmit={handleAddCustomSection} className="space-y-3">
          <div>
            <h3 className="text-sm font-semibold text-slate-900">
              Add custom section
            </h3>
            <p className="mt-0.5 text-xs text-slate-500">
              Include project-specific notes such as Security, Out of Scope, or Rollout Plan.
            </p>
          </div>
          <input
            type="text"
            value={newSectionTitle}
            onChange={(e) => setNewSectionTitle(e.target.value)}
            placeholder="Section title (e.g. Out of Scope)"
            aria-label="New section title"
            className="h-9 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20"
          />
          <textarea
            rows={3}
            value={newSectionContent}
            onChange={(e) => setNewSectionContent(e.target.value)}
            placeholder="Section content..."
            aria-label="New section content"
            className="w-full resize-y rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800 placeholder:text-slate-400 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20"
          />
          <Button type="submit" variant="secondary" disabled={!newSectionTitle.trim()}>
            <Plus className="h-4 w-4" aria-hidden="true" />
            Add section
          </Button>
        </form>
      </Card>
    </div>
  )
}
