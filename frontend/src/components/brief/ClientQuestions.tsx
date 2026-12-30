import { useState, type FormEvent } from 'react'
import { Check, Copy, Plus, Trash2 } from 'lucide-react'
import { useClipboard } from '../../hooks/useClipboard'
import type { ClientQuestion, Priority } from '../../types/brief'
import { cn } from '../../utils/cn'
import { formatQuestionsForCopy } from '../../utils/formatBrief'
import { Badge } from '../common/Badge'
import { Button } from '../common/Button'
import { Card } from '../common/Card'

interface ClientQuestionsProps {
  questions: ClientQuestion[]
  onChange?: (next: ClientQuestion[]) => void
  title?: string
  description?: string
  showAddForm?: boolean
}

const priorityBadgeVariant: Record<Priority, 'danger' | 'warning' | 'neutral'> = {
  high: 'danger',
  medium: 'warning',
  low: 'neutral',
}

const filterOptions: Array<{ id: 'all' | Priority; label: string }> = [
  { id: 'all', label: 'All' },
  { id: 'high', label: 'High priority' },
  { id: 'medium', label: 'Medium' },
  { id: 'low', label: 'Low' },
]

export function ClientQuestions({
  questions,
  onChange,
  title = 'Client questions',
  description = 'Edit wording, adjust priority, and copy clarifying questions for the client.',
  showAddForm = true,
}: ClientQuestionsProps) {
  const { copiedId, copyText } = useClipboard()
  const [filter, setFilter] = useState<'all' | Priority>('all')
  const [draftQuestion, setDraftQuestion] = useState('')
  const [draftPriority, setDraftPriority] = useState<Priority>('medium')
  const [draftCategory, setDraftCategory] = useState('Scope')

  const filteredQuestions =
    filter === 'all'
      ? questions
      : questions.filter((item) => item.priority === filter)

  const handleCopyAll = () => {
    const formatted = formatQuestionsForCopy(filteredQuestions)
    if (formatted) {
      void copyText(formatted, 'copy-all')
    }
  }

  const handleUpdateQuestion = (
    id: string,
    patch: Partial<Pick<ClientQuestion, 'question' | 'priority' | 'category'>>,
  ) => {
    if (!onChange) return
    onChange(
      questions.map((item) => (item.id === id ? { ...item, ...patch } : item)),
    )
  }

  const handleAddQuestion = (e: FormEvent) => {
    e.preventDefault()
    if (!onChange) return
    const trimmed = draftQuestion.trim()
    if (!trimmed) return

    const next: ClientQuestion = {
      id: `q-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
      question: trimmed,
      priority: draftPriority,
      category: draftCategory.trim() || 'General',
    }
    onChange([...questions, next])
    setDraftQuestion('')
  }

  const handleRemoveQuestion = (id: string) => {
    if (!onChange) return
    onChange(questions.filter((item) => item.id !== id))
  }

  return (
    <Card padding="lg" className="space-y-5">
      <div className="flex flex-col gap-3 border-b border-slate-100 pb-4 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <div className="flex items-center gap-2">
            <h3 className="text-base font-semibold text-slate-900">{title}</h3>
            <Badge variant="blue">{questions.length}</Badge>
          </div>
          <p className="mt-1 text-sm text-slate-600">{description}</p>
        </div>

        <Button
          variant="secondary"
          size="sm"
          onClick={handleCopyAll}
          disabled={filteredQuestions.length === 0}
        >
          {copiedId === 'copy-all' ? (
            <>
              <Check className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
              Copied {filter === 'all' ? 'all' : filter}
            </>
          ) : (
            <>
              <Copy className="h-3.5 w-3.5" aria-hidden="true" />
              Copy {filter === 'all' ? 'all' : filter} questions
            </>
          )}
        </Button>
      </div>

      <div className="flex flex-wrap gap-1.5" role="group" aria-label="Filter questions by priority">
        {filterOptions.map((option) => {
          const isActive = filter === option.id
          const count =
            option.id === 'all'
              ? questions.length
              : questions.filter((q) => q.priority === option.id).length
          return (
            <button
              key={option.id}
              type="button"
              onClick={() => setFilter(option.id)}
              className={cn(
                'inline-flex cursor-pointer items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors',
                isActive
                  ? 'border-blue-600 bg-blue-600 text-white'
                  : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50',
              )}
            >
              <span>{option.label}</span>
              <span
                className={cn(
                  'tabular-nums',
                  isActive ? 'text-blue-100' : 'text-slate-400',
                )}
              >
                {count}
              </span>
            </button>
          )
        })}
      </div>

      {filteredQuestions.length === 0 ? (
        <p className="rounded-lg border border-dashed border-slate-200 bg-slate-50 px-4 py-6 text-center text-sm text-slate-500">
          No questions match this priority filter.
        </p>
      ) : (
        <ul className="space-y-3">
          {filteredQuestions.map((item) => (
            <li
              key={item.id}
              className="flex flex-col gap-3 rounded-lg border border-slate-200 bg-white p-4"
            >
              <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                <div className="flex flex-wrap items-center gap-2">
                  {onChange ? (
                    <>
                      <select
                        value={item.priority}
                        onChange={(e) =>
                          handleUpdateQuestion(item.id, {
                            priority: e.target.value as Priority,
                          })
                        }
                        aria-label={`Priority for question ${item.id}`}
                        className="h-7 rounded-md border border-slate-200 bg-slate-50 px-2 text-xs font-medium text-slate-700 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20"
                      >
                        <option value="high">High priority</option>
                        <option value="medium">Medium priority</option>
                        <option value="low">Low priority</option>
                      </select>
                      <input
                        type="text"
                        value={item.category}
                        onChange={(e) =>
                          handleUpdateQuestion(item.id, {
                            category: e.target.value,
                          })
                        }
                        aria-label={`Category for question ${item.id}`}
                        placeholder="Category"
                        className="h-7 w-28 rounded-md border border-slate-200 bg-slate-50 px-2 text-xs text-slate-700 focus:border-blue-600 focus:bg-white focus:outline-none focus:ring-2 focus:ring-blue-600/20"
                      />
                    </>
                  ) : (
                    <>
                      <Badge variant={priorityBadgeVariant[item.priority]}>
                        {item.priority.charAt(0).toUpperCase() + item.priority.slice(1)} priority
                      </Badge>
                      <Badge variant="neutral">{item.category}</Badge>
                    </>
                  )}
                </div>

                <div className="flex shrink-0 items-center gap-1.5 self-end sm:self-auto">
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => void copyText(item.question, item.id)}
                    aria-label={`Copy question: ${item.question}`}
                  >
                    {copiedId === item.id ? (
                      <>
                        <Check className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
                        Copied
                      </>
                    ) : (
                      <>
                        <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                        Copy
                      </>
                    )}
                  </Button>
                  {onChange && (
                    <button
                      type="button"
                      onClick={() => handleRemoveQuestion(item.id)}
                      className="inline-flex h-8 w-8 cursor-pointer items-center justify-center rounded-lg border border-transparent text-slate-400 hover:border-rose-200 hover:bg-rose-50 hover:text-rose-600"
                      aria-label="Remove question"
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  )}
                </div>
              </div>

              {onChange ? (
                <textarea
                  rows={2}
                  value={item.question}
                  onChange={(e) =>
                    handleUpdateQuestion(item.id, { question: e.target.value })
                  }
                  aria-label="Edit client question"
                  className="w-full resize-y rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm font-medium leading-relaxed text-slate-900 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20"
                />
              ) : (
                <p className="text-sm font-medium leading-relaxed text-slate-900">
                  {item.question}
                </p>
              )}

              {item.context && (
                <p className="text-xs text-slate-500">{item.context}</p>
              )}
            </li>
          ))}
        </ul>
      )}

      {onChange && showAddForm && (
        <form
          onSubmit={handleAddQuestion}
          className="space-y-3 rounded-lg border border-slate-200 bg-slate-50/70 p-4"
        >
          <p className="text-xs font-semibold text-slate-700">
            Add custom question
          </p>
          <div className="grid gap-2.5 sm:grid-cols-[1fr_auto_auto_auto]">
            <input
              type="text"
              value={draftQuestion}
              onChange={(e) => setDraftQuestion(e.target.value)}
              placeholder="Write a question for the client..."
              className="h-9 rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20"
            />
            <select
              value={draftPriority}
              onChange={(e) => setDraftPriority(e.target.value as Priority)}
              aria-label="Question priority"
              className="h-9 rounded-lg border border-slate-300 bg-white px-2.5 text-xs font-medium text-slate-700 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20"
            >
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
            </select>
            <input
              type="text"
              value={draftCategory}
              onChange={(e) => setDraftCategory(e.target.value)}
              placeholder="Category"
              aria-label="Question category"
              className="h-9 w-full rounded-lg border border-slate-300 bg-white px-3 text-xs text-slate-700 sm:w-28 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20"
            />
            <Button type="submit" size="md" disabled={!draftQuestion.trim()}>
              <Plus className="h-4 w-4" aria-hidden="true" />
              Add
            </Button>
          </div>
        </form>
      )}
    </Card>
  )
}
