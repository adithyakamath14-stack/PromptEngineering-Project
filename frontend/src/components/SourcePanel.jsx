import { citationKey } from '../lib/answer.js'
import { dateText, jurisdictionName } from '../lib/labels.js'

// FR-F4: title, authority, date, page, section, snippet and the official URL of one citation.
// On narrow screens it is a bottom sheet that only shows while a citation is selected.
export default function SourcePanel({ citation, onClose, headingRef }) {
  if (!citation) {
    return (
      <aside className="source-panel source-panel-empty" aria-label="Source">
        <h2>Source</h2>
        <p className="muted">Select a citation to see the source passage.</p>
      </aside>
    )
  }
  const officialUrl = /^https?:\/\//.test(citation.url) ? citation.url : null

  return (
    <aside className="source-panel" aria-label="Source">
      <div className="source-top">
        <p className="chip chip-active">{citationKey(citation.doc_id, citation.page)}</p>
        <button type="button" className="button" onClick={onClose}>
          Close source
        </button>
      </div>
      <h2 ref={headingRef} tabIndex={-1}>
        {citation.title}
      </h2>
      <dl>
        <dt>Authority</dt>
        <dd>{citation.authority}</dd>
        <dt>Jurisdiction</dt>
        <dd>{jurisdictionName(citation.jurisdiction)}</dd>
        <dt>Document date</dt>
        <dd>{dateText(citation.date)}</dd>
        <dt>Page</dt>
        <dd>{citation.page} (PDF page)</dd>
        {citation.section && (
          <>
            <dt>Section</dt>
            <dd>{citation.section}</dd>
          </>
        )}
      </dl>
      <h3>Passage</h3>
      <blockquote>{citation.snippet}…</blockquote>
      {officialUrl && (
        <a className="official-link" href={officialUrl} target="_blank" rel="noopener noreferrer">
          Open official document (new tab)
        </a>
      )}
    </aside>
  )
}
