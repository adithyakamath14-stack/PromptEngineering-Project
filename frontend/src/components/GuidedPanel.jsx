import { useCallback, useEffect, useRef, useState } from 'react'
import CitationChip from './CitationChip.jsx'
import SourcePanel from './SourcePanel.jsx'
import TrustBlock from './TrustBlock.jsx'
import { guided } from '../api.js'
import { citationKey } from '../lib/answer.js'
import { TOPICS, byTopic, resultTitle } from '../lib/guided.js'

const NETWORK_ERROR = 'Could not reach the server. Check that it is running and try again.'

// FR-C and FR-H1: one question at a time; every statement of the result cites a document page.
export default function GuidedPanel({ flow, active }) {
  const [steps, setSteps] = useState([]) // answered questions, oldest first: { id, value }
  const [reply, setReply] = useState(null)
  const [choice, setChoice] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(true)
  const [selected, setSelected] = useState(null)
  const trigger = useRef(null)
  const panelHeading = useRef(null)
  const heading = useRef(null)
  const request = useRef(0)

  // Only sets state after the reply arrives, so the first effect can call it directly.
  const send = useCallback((nextSteps) => {
    const mine = ++request.current
    const latest = () => mine === request.current
    guided(flow.path, Object.fromEntries(nextSteps.map((s) => [s.id, s.value])))
      .then((result) => {
        if (!latest()) return
        if (result.status === 200 && result.body?.status) {
          setSteps(nextSteps)
          setReply(result.body)
          setChoice('')
        } else {
          setError(result.body?.message || 'The server could not process these answers. Please try again.')
        }
      })
      .catch(() => latest() && setError(NETWORK_ERROR))
      .finally(() => latest() && setBusy(false))
  }, [flow.path])

  useEffect(() => {
    send([])
  }, [send])

  function load(nextSteps) {
    setBusy(true)
    setError('')
    setSelected(null)
    send(nextSteps)
  }

  // Move focus to the new question or result after each step.
  useEffect(() => {
    if (steps.length) heading.current?.focus()
  }, [steps.length])

  const close = useCallback(() => {
    setSelected(null)
    trigger.current?.focus()
  }, [])

  useEffect(() => {
    if (!selected || !active) return undefined
    panelHeading.current?.focus({ preventScroll: true })
    const onKey = (event) => event.key === 'Escape' && close()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [selected, close, active])

  const citation = reply?.citations.find((c) => citationKey(c.doc_id, c.page) === selected)
  const question = reply?.status === 'need_more' ? reply.next_question : null

  function submit(event) {
    event.preventDefault()
    if (!choice) {
      setError('Choose one answer to continue.')
      return
    }
    load([...steps, { id: question.id, value: choice }])
  }

  return (
    <main className={citation ? 'layout app-sheet-open' : 'layout'}>
      <section className={`classify bubble guided-${flow.path}`} aria-label={flow.title} aria-busy={busy}>
        {!reply && busy && <p className="loading">Loading the first question</p>}

        {question && (
          <form onSubmit={submit} className="classify-form">
            <p className="who">Question {steps.length + 1}</p>
            <fieldset>
              <legend ref={heading} tabIndex={-1}>
                {question.text}
              </legend>
              {question.help && <p className="muted">{question.help}</p>}
              {question.options.map((option) => (
                <label key={option.id} className="choice">
                  <input
                    type="radio"
                    name={question.id}
                    value={option.id}
                    checked={choice === option.id}
                    onChange={() => {
                      setChoice(option.id)
                      setError('')
                    }}
                  />
                  <span>{option.label}</span>
                </label>
              ))}
            </fieldset>
            <button type="submit" className="button button-primary" disabled={busy}>
              Continue
            </button>
          </form>
        )}

        {reply && reply.status !== 'need_more' && (
          <div className="classify-result">
            <p className="who">Result</p>
            <h2 ref={heading} tabIndex={-1}>
              {resultTitle(reply)}
            </h2>
            {reply.notices.map((note) => (
              <p className="status-note" key={note}>
                Status note: {note}
              </p>
            ))}
            {reply.reason && <p>{reply.reason}</p>}
            {TOPICS.map(({ id, title }) => {
              const items = byTopic(reply.statements, id)
              if (!items.length) return null
              return (
                <section key={id}>
                  <h3>{title}</h3>
                  <ul>
                    {items.map((s) => (
                      <li key={`${s.doc_id}-${s.page}-${s.text}`}>
                        {s.text}{' '}
                        <CitationChip
                          docId={s.doc_id}
                          page={s.page}
                          active={selected === citationKey(s.doc_id, s.page)}
                          onSelect={(key, element) => {
                            trigger.current = element
                            setSelected(key)
                          }}
                        />
                      </li>
                    ))}
                  </ul>
                </section>
              )
            })}
            <TrustBlock escalation={reply.escalation} pointers={reply.pointers} />
            <p className="bubble-disclaimer">{reply.disclaimer}</p>
          </div>
        )}

        {error && (
          <p className="error-text" role="alert">
            {error}
          </p>
        )}
        <div className="classify-actions">
          {steps.length > 0 && (
            <>
              <button type="button" className="button" disabled={busy} onClick={() => load(steps.slice(0, -1))}>
                Previous question
              </button>
              <button type="button" className="button" disabled={busy} onClick={() => load([])}>
                Start again
              </button>
            </>
          )}
          {!question && !reply && !busy && (
            <button type="button" className="button" onClick={() => load(steps)}>
              Try again
            </button>
          )}
        </div>
      </section>
      <SourcePanel citation={citation} onClose={close} headingRef={panelHeading} />
    </main>
  )
}
