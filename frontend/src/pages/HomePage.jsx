import { hashFor } from '../lib/route.js'
import { TOPICS, destination } from '../lib/topics.js'

const ENTRIES = [
  { page: 'ask', title: 'Ask a question', text: 'Get an answer with page citations from the official documents.' },
  { page: 'classify', title: 'Classify a product', text: 'Answer a few questions to see which category of drug or product yours is.' },
  { page: 'product', title: 'Check a product description', text: 'Upload a PDF about your product and see what to check. No AI model reads the file.' },
  { page: 'abs', title: 'Benefit-sharing checklist', text: 'See what the Biological Diversity Act asks of you before using a biological resource.' },
]

export default function HomePage() {
  return (
    <div className="page home">
      <section className="home-intro">
        <h1>Rules and intellectual property for Ayurvedic products, with the page to check</h1>
        <p>
          Ask in English or Hindi. Every answer comes from official documents and cites the document and page. When the
          documents do not support an answer, the app says so instead of guessing.
        </p>
        <p className="muted">Information only, not legal advice. Laws change: check the cited page and the official source.</p>
        <ul className="entry-list">
          {ENTRIES.map((e) => (
            <li key={e.page}>
              <a className="entry-card" href={hashFor(e.page)}>
                <strong>{e.title}</strong>
                <span>{e.text}</span>
              </a>
            </li>
          ))}
        </ul>
      </section>

      <section aria-labelledby="home-topics">
        <h2 id="home-topics">Browse by topic</h2>
        <ul className="topic-grid">
          {TOPICS.map((t) => {
            const { page, params } = destination(t)
            return (
              <li key={t.id}>
                <a className="topic-card" href={hashFor(page, params)}>
                  <strong>{t.title}</strong>
                  <span>{t.blurb}</span>
                </a>
              </li>
            )
          })}
        </ul>
      </section>

      <section aria-labelledby="home-how">
        <h2 id="home-how">How it works</h2>
        <ol>
          <li>Your question is matched against the passages of the official documents.</li>
          <li>If nothing relevant is found, the app refuses and points you to a person.</li>
          <li>Otherwise the passages are given to a language model, which writes the answer and cites each page.</li>
          <li>Citations are checked: a page that was not given to the model is removed.</li>
        </ol>
        <p>
          <a href={hashFor('help')}>More in Help &amp; FAQ</a> · <a href={hashFor('sources')}>The documents used</a>
        </p>
      </section>
    </div>
  )
}
