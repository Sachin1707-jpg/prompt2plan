import { useCallback, useState } from 'react'
import type { ChecklistItem } from '../types/brief'

export function useChecklist(initialItems: ChecklistItem[] = []) {
  const [items, setItems] = useState<ChecklistItem[]>(initialItems)

  const replaceItems = useCallback((nextItems: ChecklistItem[]) => {
    setItems(nextItems.map((item) => ({ ...item })))
  }, [])

  const toggleItem = useCallback((id: string) => {
    setItems((prev) =>
      prev.map((item) =>
        item.id === id ? { ...item, completed: !item.completed } : item,
      ),
    )
  }, [])

  const updateItem = useCallback(
    (id: string, patch: Partial<Pick<ChecklistItem, 'label' | 'category'>>) => {
      setItems((prev) =>
        prev.map((item) => (item.id === id ? { ...item, ...patch } : item)),
      )
    },
    [],
  )

  const addItem = useCallback((label: string, category = 'General') => {
    const trimmed = label.trim()
    if (!trimmed) return
    const nextItem: ChecklistItem = {
      id: `chk-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
      label: trimmed,
      completed: false,
      category: category.trim() || 'General',
    }
    setItems((prev) => [...prev, nextItem])
  }, [])

  const removeItem = useCallback((id: string) => {
    setItems((prev) => prev.filter((item) => item.id !== id))
  }, [])

  const completedCount = items.filter((item) => item.completed).length

  return {
    items,
    completedCount,
    replaceItems,
    toggleItem,
    updateItem,
    addItem,
    removeItem,
  }
}
