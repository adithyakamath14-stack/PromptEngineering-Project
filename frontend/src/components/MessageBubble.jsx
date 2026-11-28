import { citationKey } from '../lib/answer.js'
import { dateText } from '../lib/labels.js'
import AnswerText from './AnswerText.jsx'
import CitationChip from './CitationChip.jsx'

function CitationList({ citations, activeKey, heading }) {
  return (
    <div className="citation-list">
      <h4>{heading}</h4>
      <ul>
        {citations.map((c) => (
          <li key={citationKey(c.doc_id, c.page)}>
            <CitationChip docId={c.doc_id} page={c.page} active={citationKey(c.doc_id, c.page) === activeKey} />
            <span className="citation-title">
              {c.title} <span className="muted">({dateText(c.date)})</span>
            </span>
          </li>
        ))}
      </ul>
    </div>
  )
}

export function QuestionBubble({ question }) {
  return (
    <article className="bubble bubble-question">
      <h2 className="who">You</h2>
      <p>{question}</p>
    </article>
  )
}

// One API response: an answer, a refusal, or the "LLM unavailable" fallback with passages (SRS section 6).
export default function MessageBubble({ status, body, activeKey }) {
  const unavailable = status === 503
  const refused = !unavailable && body.sufficient_evidence === false
  const kind = unavailable ? 'unavailable' : refused ? 'refusal' : 'answer'

  return (
    <article className={`bubble bubble-${kind}`}>
      <h2 className="who">Sahayak</h2>
      {unavailable ? (
        <>
          <p>
            <strong>The answer service is unavailable.</strong> These are the most relevant passages from the
            official documents.
          </p>
          <CitationList citations={body.citations} activeKey={activeKey} heading="Relevant passages" />
        </>
      ) : (
        <>
          <AnswerText text={body.answer} activeKey={activeKey} />
          {refused && (
            <p className="muted">Try rephrasing the question, or check the official source or a professional.</p>
          )}
          {body.citations.length > 0 && (
            <CitationList citations={body.citations} activeKey={activeKey} heading="Cited sources" />
          )}
        </>
      )}
      <p className="bubble-disclaimer">{body.disclaimer}</p>
    </article>
  )
}
