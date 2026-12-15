import { citationKey } from '../lib/answer.js'
import { dateText, jurisdictionName } from '../lib/labels.js'
import { cacheLine, tokenLine } from '../lib/tokens.js'
import AnswerText from './AnswerText.jsx'
import CitationChip from './CitationChip.jsx'
import TrustBlock from './TrustBlock.jsx'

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

export function QuestionBubble({ question, filters }) {
  return (
    <article className="bubble bubble-question">
      <h2 className="who">You</h2>
      <p>{question}</p>
      <p className="applied">{filters}</p>
    </article>
  )
}

const SCOPE_NOTE = {
  IN: 'Indian law and official documents',
  INTL: 'Treaties and international material. Not Indian law.',
}

function Reply({ jurisdiction, kind, children }) {
  const scope = jurisdiction === 'INTL' ? 'intl' : 'in'
  const name = jurisdictionName(jurisdiction)
  return (
    <article className={`bubble bubble-${kind} scope-${scope}`} aria-label={`${name} answer`}>
      <h2 className="who">
        Sahayak · <span className="scope-name">{name}</span>
      </h2>
      <p className="scope-note">{SCOPE_NOTE[jurisdiction]}</p>
      {children}
    </article>
  )
}

// The reply for one jurisdiction: loading, request error, answer, refusal, or the "LLM unavailable"
// fallback with passages (SRS section 6).
export default function MessageBubble({ reply, activeKey, onSelect, onRetry, busy }) {
  const { jurisdiction, request, phase, status, body, message } = reply

  if (phase === 'loading') {
    return (
      <Reply jurisdiction={jurisdiction} kind="loading">
        <p className="loading">Searching official documents…</p>
      </Reply>
    )
  }

  if (phase === 'error') {
    return (
      <Reply jurisdiction={jurisdiction} kind="error">
        <p>
          <strong>No answer this time.</strong> {message}
        </p>
        <button type="button" className="button" onClick={onRetry} disabled={busy}>
          Retry question
        </button>
      </Reply>
    )
  }

  const unavailable = status === 503
  const refused = !unavailable && body.sufficient_evidence === false
  const kind = unavailable ? 'unavailable' : refused ? 'refusal' : 'answer'
  const known = new Set(body.citations.map((c) => citationKey(c.doc_id, c.page)))
  const chips = { activeKey, onSelect }

  return (
    <Reply jurisdiction={jurisdiction} kind={kind}>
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
          {body.translation_notice && (
            <p className="status-note" lang="hi">
              {body.translation_notice}
            </p>
          )}
          {body.question_en && <p className="muted">Searched in English as: {body.question_en}</p>}
          <div className="answer" lang={body.language === 'hi' ? 'hi' : 'en'}>
            <AnswerText text={body.answer} sectionName={jurisdictionName(jurisdiction)} known={known} {...chips} />
          </div>
          {body.tokens && <p className="muted token-line">{tokenLine(body.tokens)}</p>}
          {body.cache && <p className="muted token-line">{cacheLine(body.cache)}</p>}
          {body.answer_en && body.answer_en !== body.answer && (
            <details className="source-text" lang="en">
              <summary>English source text (authoritative)</summary>
              <div className="answer">
                <AnswerText text={body.answer_en} sectionName={jurisdictionName(jurisdiction)} known={known} {...chips} />
              </div>
            </details>
          )}
          {refused && (
            <p className="muted">
              {request.category
                ? 'A category filter is on. Try “All categories”, or rephrase the question.'
                : 'Try rephrasing the question, or check the official source or a professional.'}
            </p>
          )}
          {body.citations.length > 0 && (
            <CitationList citations={body.citations} heading="Cited sources" {...chips} />
          )}
        </>
      )}
      <TrustBlock confidence={body.confidence} escalation={body.escalation} pointers={body.pointers} />
      <p className="bubble-disclaimer">{body.disclaimer}</p>
    </Reply>
  )
}
