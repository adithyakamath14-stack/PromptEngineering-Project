// Display helpers for the /classify result (docs/SRS.md section 6).

export const TOPICS = [
  { id: 'definition', title: 'Why this category' },
  { id: 'requirements', title: 'What it requires' },
  { id: 'ip', title: 'Intellectual property' },
  { id: 'abs', title: 'Biodiversity access and benefit sharing' },
]

export function byTopic(statements, topic) {
  return statements.filter((s) => s.topic === topic)
}
