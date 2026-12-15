import { getLinks } from '../api.js'
import { hashFor } from '../lib/route.js'
import useLoaded from '../lib/useLoaded.js'

const GROUPS = [
  { topic: 'prior_art', title: 'Search published patents' },
  { topic: 'tkdl', title: 'Traditional knowledge' },
]

// Prior art pointers (SRS FR-H2): the official search pages, taken from data/links.csv (verified links only).
export default function PriorArtPage() {
  const { status, data } = useLoaded(getLinks)
  return (
    <div className="page">
      <h1>Prior art</h1>
      <p>
        Before you file for a patent on a formulation, check whether it is already known. Published patents count as
        prior art, and so does traditional knowledge such as classical texts. This app does not search these databases
        for you: it links to the official ones.
      </p>
      {status === 'loading' && <p className="loading">Loading the links</p>}
      {status === 'failed' && (
        <p className="service-down" role="alert">
          The links could not be loaded. Check that the server is running and reload the page.
        </p>
      )}
      {status === 'ready' &&
        GROUPS.map((g) => {
          const links = data.filter((l) => l.topic === g.topic)
          if (!links.length) return null
          return (
            <section key={g.topic} aria-labelledby={`prior-${g.topic}`}>
              <h2 id={`prior-${g.topic}`}>{g.title}</h2>
              <ul className="link-list">
                {links.map((l) => (
                  <li key={l.link_id}>
                    <a href={l.url} target="_blank" rel="noopener noreferrer">
                      {l.title} (new tab)
                    </a>{' '}
                    <span className="muted">
                      {l.authority}. {l.note}
                    </span>
                  </li>
                ))}
              </ul>
            </section>
          )
        })}
      <p>
        Questions about how the examination guidelines treat traditional knowledge:{' '}
        <a href={hashFor('ask', { category: 'traditional_knowledge' })}>ask about traditional knowledge</a>.
      </p>
    </div>
  )
}
