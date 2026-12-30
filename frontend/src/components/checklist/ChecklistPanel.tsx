import { useState, type FormEvent } from 'react'
import { Check, CheckSquare, Copy, Plus, Trash2 } from 'lucide-react'
import { useClipboard } from '../../hooks/useClipboard'
import type { ChecklistItem } from '../../types/brief'
import { cn } from '../../utils/cn'
import { formatChecklistForCopy } from '../../utils/formatBrief'
import { Badge } from '../common/Badge'
import { Button } from '../common/Button'
import { Card } from '../common/Card'

interface ChecklistPanelProps {
  items: ChecklistItem[]
  completedCount: number
  onToggle: (id: string) => void
  onUpdate: (
    id: string,
    patch: Partial<Pick<ChecklistItem, 'label' | 'category'>>,
  ) => void
  onAdd: (label: string, category: string) => void
  onRemove: (id: string) => void
}

type ChecklistFilter = 'all' | 'pending' | 'completed'

export function ChecklistPanel({
  items,
  completedCount,
  onToggle,
  onUpdate,
  onAdd,
  onRemove,
}: ChecklistPanelProps) {
  const { copiedId, copyText } = useClipboard()
  const [newLabel, setNewLabel] = useState('')
  const [newCategory, setNewCategory] = useState('Scope')
  const [filter, setFilter] = useState<ChecklistFilter>('all')

  const totalCount = items.length
  const progressPercent =
    totalCount > 0 ? Math.round((completedCount / totalCount) * 100) : 0

  const filteredItems = items.filter((item) => {
    if (filter === 'pending') return !item.completed
    if (filter === 'completed') return item.completed
    return true
  })

  const handleCopyChecklist = () => {
    const formatted = formatChecklistForCopy(filteredItems)
    if (formatted) {
      void copyText(formatted, 'checklist-copy')
    }
  }

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault()
    if (!newLabel.trim()) return
    onAdd(newLabel, newCategory)
    setNewLabel('')
  }

  return (
    <Card padding="lg" className="space-y-5">
      <div className="flex flex-col gap-3 border-b border-slate-100 pb-4 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <div className="flex items-center gap-2">
            <CheckSquare className="h-4 w-4 text-blue-600" aria-hidden="true" />
            <h2 className="text-base font-semibold text-slate-900">
              Pre-kickoff checklist
            </h2>
          </div>
          <p className="mt-1 text-sm text-slate-600">
            Edit items inline, mark them complete, and copy the checklist for handoff.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Badge variant={progressPercent === 100 && totalCount > 0 ? 'success' : 'blue'}>
            {completedCount} of {totalCount} completed ({progressPercent}%)
          </Badge>
          <Button
            variant="secondary"
            size="sm"
            onClick={handleCopyChecklist}
            disabled={filteredItems.length === 0}
          >
            {copiedId === 'checklist-copy' ? (
              <>
                <Check className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
                Copied checklist
              </>
            ) : (
              <>
                <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                Copy checklist
              </>
            )}
          </Button>
        </div>
      </div>

      <div className="space-y-2">
        <div
          className="h-2 w-full overflow-hidden rounded-full bg-slate-100"
          role="progressbar"
          aria-valuenow={progressPercent}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-label="Checklist completion progress"
        >
          <div
            className="h-full rounded-full bg-blue-600 transition-all duration-200"
            style={{ width: `${progressPercent}%` }}
          />
        </div>
      </div>

      <form
        onSubmit={handleSubmit}
        className="grid gap-2.5 rounded-lg border border-slate-200 bg-slate-50/70 p-3.5 sm:grid-cols-[1fr_auto_auto]"
      >
        <input
          type="text"
          value={newLabel}
          onChange={(e) => setNewLabel(e.target.value)}
          placeholder="Add a checklist item (e.g. Confirm API rate limits)..."
          aria-label="New checklist item"
          className="h-9 rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20"
        />
        <input
          type="text"
          value={newCategory}
          onChange={(e) => setNewCategory(e.target.value)}
          placeholder="Category"
          aria-label="Checklist item category"
          className="h-9 w-full rounded-lg border border-slate-300 bg-white px-3 text-xs text-slate-700 sm:w-28 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20"
        />
        <Button type="submit" size="md" disabled={!newLabel.trim()}>
          <Plus className="h-4 w-4" aria-hidden="true" />
          Add item
        </Button>
      </form>

      <div className="flex flex-wrap gap-1.5" role="group" aria-label="Filter checklist items">
        {(['all', 'pending', 'completed'] as ChecklistFilter[]).map((tab) => {
          const isActive = filter === tab
          const count =
            tab === 'all'
              ? totalCount
              : tab === 'pending'
                ? totalCount - completedCount
                : completedCount
          return (
            <button
              key={tab}
              type="button"
              onClick={() => setFilter(tab)}
              className={cn(
                'inline-flex cursor-pointer items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium capitalize transition-colors',
                isActive
                  ? 'border-blue-600 bg-blue-600 text-white'
                  : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50',
              )}
            >
              <span>{tab}</span>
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

      {filteredItems.length === 0 ? (
        <p className="rounded-lg border border-dashed border-slate-200 bg-slate-50 px-4 py-8 text-center text-sm text-slate-500">
          {items.length === 0
            ? 'No checklist items yet. Add your first item above.'
            : 'No checklist items match this filter.'}
        </p>
      ) : (
        <ul className="divide-y divide-slate-100 rounded-lg border border-slate-200">
          {filteredItems.map((item) => (
            <li
              key={item.id}
              className="flex items-center gap-2.5 bg-white px-3.5 py-2.5 first:rounded-t-lg last:rounded-b-lg"
            >
              <input
                type="checkbox"
                checked={item.completed}
                onChange={() => onToggle(item.id)}
                aria-label={`Mark ${item.label} complete`}
                className="h-4 w-4 shrink-0 cursor-pointer rounded border-slate-300 text-blue-600 focus:ring-blue-600"
              />
              <input
                type="text"
                value={item.label}
                onChange={(e) => onUpdate(item.id, { label: e.target.value })}
                aria-label={`Edit checklist item ${item.id}`}
                className={cn(
                  'h-8 min-w-0 flex-1 rounded-md border border-transparent bg-transparent px-2 text-sm hover:border-slate-200 focus:border-blue-600 focus:bg-white focus:outline-none focus:ring-2 focus:ring-blue-600/20',
                  item.completed
                    ? 'text-slate-400 line-through'
                    : 'text-slate-800',
                )}
              />
              <input
                type="text"
                value={item.category}
                onChange={(e) => onUpdate(item.id, { category: e.target.value })}
                aria-label={`Edit category for ${item.id}`}
                className="hidden h-7 w-28 shrink-0 rounded-md border border-slate-200 bg-slate-50 px-2 text-xs text-slate-600 sm:block focus:border-blue-600 focus:bg-white focus:outline-none focus:ring-2 focus:ring-blue-600/20"
              />
              <button
                type="button"
                onClick={() => onRemove(item.id)}
                className="inline-flex h-8 w-8 shrink-0 cursor-pointer items-center justify-center rounded-lg text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                aria-label={`Remove ${item.label}`}
              >
                <Trash2 className="h-4 w-4" aria-hidden="true" />
              </button>
            </li>
          ))}
        </ul>
      )}
    </Card>
  )
}
