// The "IP Categories" menu and the home page cards. A topic opens the question page with a category chosen, or
// another page. Texts describe what the documents in the collection cover; they are not legal statements.
// Example questions were answered with citations in the Day 25 evaluation (data/eval/answers_day25.json,
// data/eval/penalty_day25_*.json); Q22 (patent examination deadline) is left out because its answer used a rule
// that a later amendment changed.

export const TOPICS = [
  {
    id: 'patent', title: 'Patent guidance', category: 'patent',
    blurb: 'Novelty, inventive step and what the Patents Act does not allow to be patented, including traditional knowledge.',
    examples: [
      'Can a new combination of known herbal ingredients be patented if it shows a synergistic effect?',
      'Can someone oppose a patent because the invention is already known in local or indigenous traditional knowledge?',
    ],
  },
  {
    id: 'trademark', title: 'Trade mark protection', category: 'trademark',
    blurb: 'Registering, renewing and defending a brand name, logo or pack design.',
    examples: [
      'How long is a trademark registration valid in India and can it be renewed?',
      'How can I get my trademark declared a well-known trademark?',
    ],
  },
  {
    id: 'traditional_knowledge', title: 'Traditional knowledge', category: 'traditional_knowledge',
    blurb: 'Prior art from the Traditional Knowledge Digital Library, public-domain knowledge and defensive protection.',
    examples: [
      'What is the Traditional Knowledge Digital Library and who can access it?',
      'What is the difference between defensive and positive protection of traditional knowledge?',
    ],
  },
  {
    id: 'biodiversity_abs', title: 'Biodiversity and benefit sharing', category: 'biodiversity_abs',
    blurb: 'Approvals of the biodiversity authorities and the sharing of benefits when biological resources are used.',
    examples: [
      'How is benefit sharing calculated for commercial use of biological resources?',
      'Are cultivated medicinal plants exempt from benefit-sharing obligations?',
      'How do I obtain a certificate of origin for cultivated medicinal plants?',
    ],
  },
  {
    id: 'geographical_indication', title: 'Geographical indications', category: 'geographical_indication',
    blurb: 'Names that link a product to a region, such as regional herbs and classical products.',
    examples: ['How long is a geographical indication registration valid and can it be renewed?'],
  },
  {
    id: 'guided', title: 'Guided pathway', page: 'classify',
    blurb: 'Not sure what your product is? Answer a few questions to see which category of drug or product it falls in.',
  },
  {
    id: 'ayush_regulatory', title: 'Regulatory and AYUSH', category: 'ayush_regulatory',
    blurb: 'Licences, good manufacturing practice, labelling and penalties for Ayurvedic, Siddha and Unani drugs.',
    examples: [
      'What licence do I need to manufacture an Ayurvedic medicine for sale in India?',
      'What Good Manufacturing Practice requirements apply to an Ayurvedic manufacturing unit?',
      'What is the penalty for manufacturing or selling a spurious or adulterated Ayurvedic drug?',
    ],
  },
  {
    id: 'prior_art', title: 'Prior art', page: 'prior-art',
    blurb: 'Where to search existing patents and traditional knowledge before you file.',
  },
  {
    id: 'sources', title: 'Statutory sources', page: 'sources',
    blurb: 'The official Acts, rules, guidelines and treaties the answers are drawn from, with dates and links.',
  },
]

// Further categories in the collection, shown under "More categories".
export const MORE_TOPICS = [
  { id: 'design', title: 'Designs', category: 'design', examples: ['What amounts to piracy of a registered design?'] },
  { id: 'copyright', title: 'Copyright', category: 'copyright',
    examples: ['How long does copyright last in a published literary work?'] },
  { id: 'plant_variety', title: 'Plant varieties', category: 'plant_variety' },
  { id: 'advertising_labelling', title: 'Advertising', category: 'advertising_labelling' },
  { id: 'food_cosmetic', title: 'Food and cosmetics', category: 'food_cosmetic' },
  { id: 'drug_regulation', title: 'Drug regulation', category: 'drug_regulation' },
  { id: 'international_ip', title: 'International IP treaties', category: 'international_ip' },
]

/** The route a topic leads to: { page, params }. */
export function destination(topic) {
  return topic.page ? { page: topic.page, params: {} } : { page: 'ask', params: { category: topic.category } }
}

/** Example questions for a category code, from the topics above. */
export function examplesFor(category) {
  return [...TOPICS, ...MORE_TOPICS].find((t) => t.category === category)?.examples ?? []
}
