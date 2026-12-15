// Cards of the "IP Category Explorer" (the carousel). Everything countable is derived from GET /sources, so a
// card can never show a number or title that is not in the registry. Descriptions only say what kinds of
// documents the library holds; they make no statement about the law.
import { CATEGORIES } from './labels.js'

// code -> [thin line, heavy line, illustration file, accent colour (checked for contrast in the tests)]
const LOOK = {
  ayush_regulatory: ['Drug licensing', 'AYUSH regulation', 'leaf', '#2f6b3a'],
  patent: ['Inventions', 'Patents', 'bulb', '#35518f'],
  trademark: ['Brand names', 'Trade marks', 'shield', '#7a3b8f'],
  biodiversity_abs: ['Biological resources', 'Biodiversity and benefit sharing', 'tree', '#1f6b5c'],
  traditional_knowledge: ['Community knowledge', 'Traditional knowledge', 'scroll', '#8a4b1f'],
  drug_regulation: ['Medicines', 'Drug regulation', 'mortar', '#8f2f3f'],
  food_cosmetic: ['Everyday products', 'Food and cosmetics', 'jar', '#8a5a00'],
  geographical_indication: ['Place of origin', 'Geographical indications', 'pin', '#2c6275'],
  copyright: ['Written works', 'Copyright', 'pages', '#4b4f8a'],
  design: ['Shape and pattern', 'Designs', 'shapes', '#93361f'],
  plant_variety: ['Seeds and varieties', 'Plant varieties', 'sprout', '#4d6b14'],
  advertising_labelling: ['Claims to the public', 'Advertising', 'megaphone', '#9a2f6a'],
  international_ip: ['Across borders', 'International IP treaties', 'globe', '#245a8c'],
}

// doc_type -> [one, several]
const KINDS = {
  act: ['Act', 'Acts'],
  rules: ['set of Rules', 'sets of Rules'],
  regulation: ['Regulation', 'Regulations'],
  notification: ['gazette notification', 'gazette notifications'],
  guideline: ['guideline or brief', 'guidelines and briefs'],
  guidance: ['guidance document', 'guidance documents'],
  treaty: ['international treaty', 'international treaties'],
  directive: ['EU directive', 'EU directives'],
}

const list = (items) =>
  items.length < 2 ? items.join('') : `${items.slice(0, -1).join(', ')} and ${items[items.length - 1]}`

/** "In our library: 2 Acts and 1 set of Rules." */
export function describe(documents) {
  const counts = new Map()
  for (const d of documents) counts.set(d.doc_type, (counts.get(d.doc_type) ?? 0) + 1)
  const kinds = Object.keys(KINDS)
    .filter((k) => counts.has(k))
    .map((k) => `${counts.get(k)} ${KINDS[k][counts.get(k) === 1 ? 0 : 1]}`)
  const other = documents.length - [...counts].filter(([k]) => KINDS[k]).reduce((n, [, c]) => n + c, 0)
  if (other) kinds.push(`${other} other ${other === 1 ? 'document' : 'documents'}`)
  return `In our library: ${list(kinds)}.`
}

export function scopeOf(documents) {
  const found = new Set(documents.map((d) => d.jurisdiction))
  if (found.has('IN') && found.has('INTL')) return 'India and International'
  return found.has('INTL') ? 'International' : 'India'
}

/** One card per category of the Ask form that has at least one document, in the order of that filter. */
export function categoryCards(sources) {
  return CATEGORIES.filter((c) => c.value).flatMap(({ value, label }) => {
    const documents = sources.filter((s) => s.category === value)
    if (!documents.length) return []
    const [title = label, subtitle = label, art = 'pages', accent = '#1f6b4a'] = LOOK[value] ?? []
    return [
      {
        id: value,
        name: label,
        title,
        subtitle,
        scope: scopeOf(documents),
        docCount: documents.length,
        documents: documents.map((d) => ({
          docId: d.doc_id,
          title: d.title,
          officialLink: /^https?:\/\//.test(d.official_url) ? d.official_url : null,
        })),
        description: describe(documents),
        accent,
        illustration: `/illustrations/${art}.svg`,
      },
    ]
  })
}
