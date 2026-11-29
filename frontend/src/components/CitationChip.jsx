import { citationKey } from '../lib/answer.js'

// A [DOC_ID p.N] reference. With onSelect it is a button that opens the source panel (FR-F4).
export default function CitationChip({ docId, page, active = false, onSelect }) {
  const key = citationKey(docId, page)
  if (!onSelect) return <span className="chip">{key}</span>
  return (
    <button
      type="button"
      className={active ? 'chip chip-button chip-active' : 'chip chip-button'}
      aria-pressed={active}
      aria-label={`Show source ${key}`}
      onClick={(event) => onSelect(key, event.currentTarget)}
    >
      {key}
    </button>
  )
}
