// Turns the filter bar into /ask request bodies (docs/SRS.md section 6).
// "Both" becomes two separate requests, India first, so the two answers are retrieved, written and cited
// independently and can never be merged (FR-J2).
import { CATEGORIES, jurisdictionName } from './labels.js'

export const MAX_INGREDIENTS = 30

export function splitIngredients(text) {
  return (text || '').split(/[,;\n]/).map((s) => s.trim()).filter(Boolean)
}

/** '' if the filters can be sent, otherwise the message to show. */
export function validateFilters(filters) {
  return splitIngredients(filters.ingredients).length > MAX_INGREDIENTS
    ? `Please list at most ${MAX_INGREDIENTS} ingredients in the product details.`
    : ''
}

function productFrom(filters) {
  const product = {}
  if (filters.productName.trim()) product.name = filters.productName.trim()
  if (filters.productType.trim()) product.type = filters.productType.trim()
  const ingredients = splitIngredients(filters.ingredients)
  if (ingredients.length) product.ingredients = ingredients
  return Object.keys(product).length ? product : undefined
}

export function buildRequests(question, filters) {
  const product = productFrom(filters)
  const jurisdictions = filters.jurisdiction === 'ALL' ? ['IN', 'INTL'] : [filters.jurisdiction]
  return jurisdictions.map((jurisdiction) => ({
    question: question.trim(),
    jurisdiction,
    ...(filters.category && { category: filters.category }),
    ...(product && { product }),
    ...(filters.language === 'hi' && { language: 'hi' }),
  }))
}

/** One line under the question saying what was applied. */
export function describeFilters(requests) {
  const [first] = requests
  const parts = [requests.length > 1 ? 'India and International' : jurisdictionName(first.jurisdiction)]
  if (first.category) parts.push(CATEGORIES.find((c) => c.value === first.category)?.label ?? first.category)
  if (first.product) parts.push(`Product: ${first.product.name || first.product.type || 'details added'}`)
  if (first.language === 'hi') parts.push('Answer in Hindi')
  return parts.join(' · ')
}
