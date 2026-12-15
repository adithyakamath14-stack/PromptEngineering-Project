import { useMemo, useState } from 'react'
import { getSources } from '../api.js'
import { CATEGORIES, dateText, jurisdictionName } from '../lib/labels.js'
import { categoryName, matches } from '../lib/sourceSearch.js'
import { hashFor } from '../lib/route.js'
import useLoaded from '../lib/useLoaded.js'

const officialUrl = (url) => (/^https?:\/\//.test(url) ? url : null)

// The collection the answers are drawn from: each document with its authority, date, status note and official link.
export default function SourcesPage({ initialQuery = '' }) {
  const { status, data } = useLoaded(getSources)
  const [query, setQuery] = useState(initialQuery)
  const [jurisdiction, setJurisdiction] = useState('ALL')
  const [category, setCategory] = useState('')

  const shown = useMemo(
    () =>
      (data ?? []).filter(
        (s) =>
          (jurisdiction === 'ALL' || s.jurisdiction === jurisdiction) &&
          (!category || s.category === category) &&
          matches(s, query),
      ),
    [data, query, jurisdiction, category],
  )

  return (
    <div className="page">
      <h1>Sources</h1>
      <p className="muted">
        Answers use only these official documents. Dates are those of the copy held here; a document may have been
        amended since, so follow the official link for the current text.
      </p>
      <form className="filters" onSubmit={(e) => e.preventDefault()} role="search" aria-label="Filter the documents">
        <label className="field">
          <span>Search</span>
          <input type="search" value={query} maxLength={100} onChange={(e) => setQuery(e.target.value)} />
        </label>
        <fieldset className="segmented">
          <legend>Jurisdiction</legend>
          <div>
            {[
              ['ALL', 'Both'],
              ['IN', 'India'],
              ['INTL', 'International'],
            ].map(([value, label]) => (
              <label key={value}>
                <input
                  type="radio"
                  name="source-jurisdiction"
                  value={value}
                  checked={jurisdiction === value}
                  onChange={() => setJurisdiction(value)}
                />
                <span>{label}</span>
              </label>
            ))}
          </div>
        </fieldset>
        <label className="field">
          <span>Category</span>
          <select value={category} onChange={(e) => setCategory(e.target.value)}>
            {CATEGORIES.map((c) => (
              <option key={c.value} value={c.value}>
                {c.label}
              </option>
            ))}
          </select>
        </label>
      </form>

      {status === 'loading' && <p className="loading">Loading the list</p>}
      {status === 'failed' && (
        <p className="service-down" role="alert">
          The list could not be loaded. Check that the server is running and reload the page.
        </p>
      )}
      {status === 'ready' && (
        <>
          <p role="status">
            Showing {shown.length} of {data.length} documents.
          </p>
          {shown.length === 0 && <p>No document matches. Try fewer words or clear the filters.</p>}
          <ul className="source-list">
            {shown.map((s) => (
              <li key={s.doc_id} className={`source-card scope-${s.jurisdiction === 'INTL' ? 'intl' : 'in'}`}>
                <h2>
                  {s.title} <span className="chip">{s.doc_id}</span>
                </h2>
                <p className="muted">
                  {s.authority} · {jurisdictionName(s.jurisdiction)} · {categoryName(s.category)} · {dateText(s.date)}
                </p>
                {s.notice && <p className="status-note">Status note: {s.notice}</p>}
                <p className="source-actions">
                  {officialUrl(s.official_url) && (
                    <a href={s.official_url} target="_blank" rel="noopener noreferrer">
                      Open official document (new tab)
                    </a>
                  )}{' '}
                  {s.jurisdiction === 'IN' && (
                    <a href={hashFor('ask', { category: s.category })}>Ask about {categoryName(s.category).toLowerCase()}</a>
                  )}
                </p>
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  )
}
