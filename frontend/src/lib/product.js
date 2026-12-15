// The "Check a PDF" page (docs/SRS.md FR-D and section 6, POST /analyze).
export const MAX_PDF_BYTES = 25 * 1024 * 1024

/** '' if the file can be sent, otherwise the message to show. */
export function validatePdf(file) {
  if (!file) return 'Choose a PDF file first.'
  if (file.type !== 'application/pdf' && !/\.pdf$/i.test(file.name)) return 'Choose a PDF file.'
  if (file.size === 0) return 'This file is empty.'
  if (file.size > MAX_PDF_BYTES) return 'This file is larger than 25 MB.'
  return ''
}

/** The filters for a topic's question: its own jurisdiction and category, the rest unchanged. */
export function filtersForTopic(filters, topic) {
  return { ...filters, jurisdiction: topic.jurisdiction, category: topic.category ?? '' }
}
