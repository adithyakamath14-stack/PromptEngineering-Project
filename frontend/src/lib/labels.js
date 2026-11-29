// Display names for the API's codes (SRS section 6 and CR-4).

export const JURISDICTIONS = [
  { value: 'ALL', label: 'Both' },
  { value: 'IN', label: 'India' },
  { value: 'INTL', label: 'International' },
]

export const LANGUAGES = [
  { value: 'en', label: 'English' },
  { value: 'hi', label: 'हिन्दी' },
]

export const CATEGORIES = [
  { value: '', label: 'All categories' },
  { value: 'ayush_regulatory', label: 'AYUSH regulation' },
  { value: 'patent', label: 'Patents' },
  { value: 'trademark', label: 'Trade marks' },
  { value: 'biodiversity_abs', label: 'Biodiversity and benefit sharing' },
  { value: 'traditional_knowledge', label: 'Traditional knowledge' },
  { value: 'drug_regulation', label: 'Drug regulation' },
  { value: 'food_cosmetic', label: 'Food and cosmetics' },
  { value: 'geographical_indication', label: 'Geographical indications' },
  { value: 'copyright', label: 'Copyright' },
  { value: 'design', label: 'Designs' },
  { value: 'plant_variety', label: 'Plant varieties' },
  { value: 'advertising_labelling', label: 'Advertising' },
  { value: 'international_ip', label: 'International IP treaties' },
]

export function jurisdictionName(code) {
  return code === 'INTL' ? 'International' : code === 'IN' ? 'India' : code
}

/** The document date exactly as registered (some documents only print a year). */
export function dateText(date) {
  return date || 'undated'
}
