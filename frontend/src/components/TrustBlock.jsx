import { translator } from '../lib/hindi.js'

const LEVEL = { high: 'High', medium: 'Medium', low: 'Low' }

function LinkList({ links }) {
  return (
    <ul className="link-list">
      {links
        .filter((l) => /^https:\/\//.test(l.url))
        .map((l) => (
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
  )
}

// FR-T2 search support, FR-T3 the way to a person, FR-H2/H3 official search and registry pages.
export default function TrustBlock({ confidence, escalation, pointers, language }) {
  const t = translator(language)
  return (
    <>
      {confidence && (
        <div className="confidence">
          <p>
            <span className={`level level-${confidence.level}`}>Search support: {LEVEL[confidence.level]}</span>{' '}
            {confidence.reason}
          </p>
          <p className="muted">{confidence.note}</p>
        </div>
      )}
      {escalation && (
        <div className="escalation">
          <h3>{t('Ask a person')}</h3>
          <p>{t(escalation.message)}</p>
          <LinkList links={escalation.links} />
        </div>
      )}
      {pointers?.length > 0 && (
        <div className="pointers">
          <h3>{t('Official search and registry pages')}</h3>
          <LinkList links={pointers} />
        </div>
      )}
    </>
  )
}
