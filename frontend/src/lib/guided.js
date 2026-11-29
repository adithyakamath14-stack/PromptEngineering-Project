// Display helpers for the /classify and /abs results (docs/SRS.md section 6).

export const FLOWS = [
  { path: 'classify', label: 'Classify a product', title: 'Product classification' },
  { path: 'abs', label: 'Benefit-sharing checklist', title: 'Access and benefit-sharing checklist' },
]

export const TOPICS = [
  { id: 'definition', title: 'Why this category' },
  { id: 'requirements', title: 'What it requires' },
  { id: 'ip', title: 'Intellectual property' },
  { id: 'abs', title: 'Biodiversity access and benefit sharing' },
  { id: 'duty', title: 'What the Act requires' },
  { id: 'form', title: 'How to apply' },
  { id: 'benefit', title: 'Benefit sharing' },
]

export function byTopic(statements, topic) {
  return statements.filter((s) => s.topic === topic)
}

export function resultTitle(reply) {
  if (reply.category) return reply.category.label
  return reply.status === 'checklist' ? 'Your checklist' : 'Cannot determine'
}
