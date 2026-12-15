import { useEffect, useRef } from 'react'
import MessageBubble, { QuestionBubble } from './MessageBubble.jsx'
import { savingsLine, sessionSavings } from '../lib/tokens.js'

function EmptyState({ examples, onExample }) {
  return (
    <div className="empty">
      <h2>Ask about Ayurveda rules and intellectual property</h2>
      <p className="muted">
        Drug licensing, patents, trade marks, biodiversity and benefit sharing, and traditional knowledge.
        Answers come only from official documents, with page citations.
      </p>
      <ul>
        {examples.map((q) => (
          <li key={q}>
            <button type="button" className="example" onClick={() => onExample(q)}>
              {q}
            </button>
          </li>
        ))}
      </ul>
    </div>
  )
}

export default function ChatWindow({ exchanges, examples, selected, onSelect, onRetry, onExample, busy }) {
  const latest = useRef(null)

  // Bring each new question into view; the answer then appears below it.
  useEffect(() => {
    latest.current?.scrollIntoView({ block: 'start' })
  }, [exchanges.length])

  if (exchanges.length === 0) {
    return (
      <section className="chat" aria-label="Conversation">
        <EmptyState examples={examples} onExample={onExample} />
      </section>
    )
  }

  const savings = sessionSavings(exchanges)
  return (
    <section className="chat" aria-label="Conversation">
      {exchanges.map((x, i) => (
        <div className="exchange" key={x.id} ref={i === exchanges.length - 1 ? latest : undefined}>
          <QuestionBubble question={x.question} filters={x.filters} />
          {x.replies.map((reply) => (
            <MessageBubble
              key={reply.jurisdiction}
              reply={reply}
              activeKey={
                selected?.exchangeId === x.id && selected.jurisdiction === reply.jurisdiction
                  ? selected.key
                  : undefined
              }
              onSelect={(key, trigger) => onSelect(x.id, reply.jurisdiction, key, trigger)}
              onRetry={() => onRetry(x.id, reply)}
              busy={busy}
            />
          ))}
        </div>
      ))}
      {savings && <p className="muted session-savings">{savingsLine(savings)}</p>}
    </section>
  )
}
