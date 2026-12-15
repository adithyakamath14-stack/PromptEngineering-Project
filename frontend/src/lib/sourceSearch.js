import { CATEGORIES } from './labels.js'

export const categoryName = (code) => CATEGORIES.find((c) => c.value === code)?.label ?? code

/** Documents whose id, title, authority or category name contains every word typed (case does not matter). */
export function matches(source, query) {
  const text = `${source.doc_id} ${source.title} ${source.authority} ${categoryName(source.category)}`.toLowerCase()
  return query.toLowerCase().split(/\s+/).filter(Boolean).every((word) => text.includes(word))
}
