import { getLinks } from '../api.js'
import { hashFor } from '../lib/route.js'
import useLoaded from '../lib/useLoaded.js'

const FAQ = [
  [
    'What is IP-SAKTI Sahayak?',
    'An information assistant for the rules and intellectual property that apply to Ayurvedic products in India: ' +
      'drug licensing, patents, trade marks, biodiversity and benefit sharing, traditional knowledge, and related areas. ' +
      'It is a student project. It is not an authority and does not give legal advice.',
  ],
  [
    'Where do the answers come from?',
    'Only from the official documents listed on the Sources page. Each statement carries a citation such as ' +
      '[IP-004 p.19]: the document and its PDF page. Select a citation to read the passage and open the official document.',
  ],
  [
    'Can an answer be wrong?',
    'Yes. The app can miss a provision, especially one on another passage of the same page or in a table, and the ' +
      'documents may have been amended since the copy held here. A citation shows where the answer comes from, not that ' +
      'the answer is complete. Check the cited page before relying on it.',
  ],
  [
    'What does "The provided documents do not contain enough information" mean?',
    'The search found nothing relevant enough, or the model could not support an answer from it. It does not mean ' +
      'that the law is silent. Rephrase the question, check the official source, or ask a person.',
  ],
  [
    'What is "Search support"?',
    'A rating of how well the two search methods agree on the pages cited. It is not the chance that the answer is ' +
      'legally right.',
  ],
  [
    'What do the Classify and Benefit-sharing pages do?',
    'They ask a few questions and apply fixed rules, each quoted from a cited page. No language model is involved. ' +
      'The rules are our reading of the provisions and have not been reviewed by a regulatory expert.',
  ],
  [
    'Can I use Hindi?',
    'Yes: choose हिन्दी as the answer language, or type your question in Hindi. The question is translated to ' +
      'English, answered from the English documents and translated back by machine. The English text is the ' +
      'authoritative one and is shown with every Hindi answer. Buttons and headings are English only.',
  ],
  [
    'What happens to my question?',
    'Questions are sent to the Gemini service of Google to write the answer. Do not enter personal details or ' +
      'unpublished inventions. The privacy notice below has the details.',
  ],
  [
    'Why do some answers start with "Status note"?',
    'A note is shown whenever the answer cites a document whose copy is known to be partly out of date, or which is ' +
      'not Indian law, such as a treaty that is not in force.',
  ],
]

// Help and FAQ. `onOpenPrivacy` opens the privacy notice and choices.
export default function HelpPage({ onOpenPrivacy }) {
  const { data } = useLoaded(getLinks)
  const facilitators = (data ?? []).filter((l) => l.topic === 'escalation')
  return (
    <div className="page">
      <h1>Help &amp; FAQ</h1>
      <div className="faq">
        {FAQ.map(([question, answer]) => (
          <details key={question}>
            <summary>{question}</summary>
            <p>{answer}</p>
          </details>
        ))}
      </div>
      <p>
        <button type="button" className="button" onClick={onOpenPrivacy}>
          Privacy notice and choices
        </button>
      </p>
      <section aria-labelledby="help-person">
        <h2 id="help-person">Talk to a person</h2>
        <p>
          For a decision that matters, ask a qualified IP facilitator, a registered patent or trade mark agent, or the
          authority that handles the subject.
        </p>
        {facilitators.length > 0 && (
          <ul className="link-list">
            {facilitators.map((l) => (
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
        )}
      </section>
      <p>
        <a href={hashFor('sources')}>The documents used</a> · <a href={hashFor('ask')}>Ask a question</a>
      </p>
    </div>
  )
}
