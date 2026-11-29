import { citationKey } from '../lib/answer.js'
import { dateText } from '../lib/labels.js'
import AnswerText from './AnswerText.jsx'
import CitationChip from './CitationChip.jsx'

function CitationList({ citations, activeKey, onSelect, heading }) {
  return (
    <div className="citation-list">
      <h4>{heading}</h4>
      <ul>
        {citations.map((c) => {
          const key = citationKey(c.doc_id, c.page)
          return (
            <li key={key}>
              <CitationChip docId={c.doc_id} page={c.page} active={key === activeKey} onSelect={onSelect} />
              <span className="citation-title">
                {c.title} <span className="muted">({dateText(c.date)})</span>
              </span>
            </li>
          )
        })}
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

// The reply to one question: loading, request error, answer, refusal, or the "LLM unavailable"
// fallback with passages (SRS section 6).
export default function MessageBubble({ exchange, activeKey, onSelect, onRetry, busy }) {
  const { phase, status, body, message } = exchange

  if (phase === 'loading') {
    return (
      <article className="bubble bubble-loading">
        <h2 className="who">Sahayak</h2>
        <p className="loading">Searching official documents…</p>
      </article>
    )
  }

  if (phase === 'error') {
    return (
      <article className="bubble bubble-error">
        <h2 className="who">Sahayak</h2>
        <p>
          <strong>No answer this time.</strong> {message}
        </p>
        <button type="button" className="button" onClick={onRetry} disabled={busy}>
          Retry question
        </button>
      </article>
    )
  }

  const unavailable = status === 503
  const refused = !unavailable && body.sufficient_evidence === false
  const kind = unavailable ? 'unavailable' : refused ? 'refusal' : 'answer'
  const known = new Set(body.citations.map((c) => citationKey(c.doc_id, c.page)))
  const chips = { activeKey, onSelect }

  return (
    <article className={`bubble bubble-${kind}`}>
      <h2 className="who">Sahayak</h2>
      {unavailable ? (
        <>
          <p>
            <strong>The answer service is unavailable.</strong> These are the most relevant passages from the
            official documents.
          </p>
          <CitationList citations={body.citations} heading="Relevant passages" {...chips} />
          <button type="button" className="button" onClick={onRetry} disabled={busy}>
            Retry question
          </button>
        </>
      ) : (
        <>
          <AnswerText text={body.answer} known={known} {...chips} />
          {refused && (
            <p className="muted">Try rephrasing the question, or check the official source or a professional.</p>
          )}
          {body.citations.length > 0 && (
            <CitationList citations={body.citations} heading="Cited sources" {...chips} />
          )}
        </>
      )}
      <p className="bubble-disclaimer">{body.disclaimer}</p>
    </article>
  )
}
