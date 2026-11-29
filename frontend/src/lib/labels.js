// Display names for the API's codes (SRS section 6 and CR-4).

export const JURISDICTIONS = [
  { value: 'ALL', label: 'Both' },
  { value: 'IN', label: 'India' },
  { value: 'INTL', label: 'International' },
]

export const CATEGORIES = [
  { value: '', label: 'All categories' },
  { value: 'ayush_regulatory', label: 'AYUSH regulation' },
  { value: 'patent', label: 'Patents' },
  { value: 'trademark', label: 'Trade marks' },
  { value: 'biodiversity_abs', label: 'Biodiversity and benefit sharing' },
  { value: 'traditional_knowledge', label: 'Traditional knowledge' },
]

export function jurisdictionName(code) {
  return code === 'INTL' ? 'International' : code === 'IN' ? 'India' : code
}

/** The document date exactly as registered (some documents only print a year). */
export function dateText(date) {
  return date || 'undated'
}
