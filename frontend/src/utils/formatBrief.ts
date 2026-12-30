import type { ChecklistItem, ClientQuestion, ProjectBrief } from '../types/brief'

const TBC = 'To be confirmed'

export function formatQuestionsForCopy(questions: ClientQuestion[]): string {
  if (questions.length === 0) return ''
  return questions
    .map((item, index) => {
      const priorityTag = item.priority.toUpperCase()
      return `${index + 1}. [${priorityTag}] (${item.category}) ${item.question}`
    })
    .join('\n')
}

export function formatChecklistForCopy(items: ChecklistItem[]): string {
  if (items.length === 0) return ''
  return items
    .map(
      (item) =>
        `- [${item.completed ? 'x' : ' '}] ${item.label} (${item.category})`,
    )
    .join('\n')
}

export function formatBriefAsMarkdown(
  brief: ProjectBrief,
  checklist: ChecklistItem[] = [],
): string {
  const sections: string[] = [
    `# ${brief.title || TBC}`,
    `**Client:** ${brief.clientName || TBC}`,
    `**Timeline / Deadline:** ${brief.deadline || TBC}`,
    '',
    '## 1. Project Overview',
    brief.overview.trim() || TBC,
  ]

  const addBullets = (heading: string, items: string[]) => {
    sections.push('', `## ${heading}`)
    const cleaned = items.map((item) => item.trim()).filter(Boolean)
    if (cleaned.length === 0) {
      sections.push(`- ${TBC}`)
      return
    }
    for (const item of cleaned) {
      sections.push(`- ${item}`)
    }
  }

  addBullets('2. Confirmed Requirements', brief.confirmedRequirements)
  addBullets('3. Deliverables', brief.deliverables)
  addBullets('4. Features', brief.features)
  addBullets('5. Constraints', brief.constraints)

  sections.push('', '## 6. Responsibilities')
  sections.push('### Client')
  const clientResp = brief.responsibilities.client.map((s) => s.trim()).filter(Boolean)
  if (clientResp.length === 0) {
    sections.push(`- ${TBC}`)
  } else {
    for (const item of clientResp) sections.push(`- ${item}`)
  }
  sections.push('', '### Delivery Team')
  const teamResp = brief.responsibilities.team.map((s) => s.trim()).filter(Boolean)
  if (teamResp.length === 0) {
    sections.push(`- ${TBC}`)
  } else {
    for (const item of teamResp) sections.push(`- ${item}`)
  }

  sections.push('', '## 7. Timeline')
  sections.push(`- **Deadline:** ${brief.deadline.trim() || TBC}`)
  if (brief.deadlineNotes.trim()) {
    sections.push(`- **Notes:** ${brief.deadlineNotes.trim()}`)
  }

  sections.push('', '## 8. Unresolved Decisions')
  if (brief.unresolvedDecisions.length === 0) {
    sections.push(`- ${TBC}`)
  } else {
    for (const decision of brief.unresolvedDecisions) {
      sections.push(`- [${decision.resolved ? 'x' : ' '}] ${decision.text}`)
    }
  }

  sections.push('', '## 9. Client Questions')
  if (brief.clientQuestions.length === 0) {
    sections.push(`- ${TBC}`)
  } else {
    sections.push(formatQuestionsForCopy(brief.clientQuestions))
  }

  addBullets('10. Acceptance Criteria', brief.acceptanceCriteria)

  for (const custom of brief.customSections) {
    const heading = custom.title.trim() || 'Additional Section'
    sections.push('', `## ${heading}`, custom.content.trim() || TBC)
  }

  if (checklist.length > 0) {
    sections.push('', '## Pre-Kickoff Checklist', formatChecklistForCopy(checklist))
  }

  return sections.join('\n')
}
