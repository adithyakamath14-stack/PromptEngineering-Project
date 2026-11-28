import { citationKey } from '../lib/answer.js'

// A [DOC_ID p.N] reference. It becomes a button that opens the source panel on Day 16.
export default function CitationChip({ docId, page, active = false }) {
  return <span className={active ? 'chip chip-active' : 'chip'}>{citationKey(docId, page)}</span>
}
