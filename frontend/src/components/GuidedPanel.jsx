import { useCallback, useEffect, useRef, useState } from 'react'
import CitationChip from './CitationChip.jsx'
import PdfLines from './PdfLines.jsx'
import SourcePanel from './SourcePanel.jsx'
import TrustBlock from './TrustBlock.jsx'
import { guided } from '../api.js'
import { citationKey } from '../lib/answer.js'
import { TOPICS, byTopic, resultTitle } from '../lib/guided.js'
import { MACHINE_NOTE, translator } from '../lib/hindi.js'

const NETWORK_ERROR = 'Could not reach the server. Check that it is running and try again.'

// FR-C and FR-H1: one question at a time; every statement of the result cites a document page.
// `suggestions` (from a PDF, FR-D3) pre-selects an answer and shows its line; the user still confirms.
export default function GuidedPanel({ flow, active, suggestions, language }) {
  const t = translator(language)
  const hindi = language === 'hi'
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
          setChoice(suggestions?.[result.body.next_question?.id]?.option ?? '')
        } else {
          setError(result.body?.message || 'The server could not process these answers. Please try again.')
        }
      })
      .catch(() => latest() && setError(NETWORK_ERROR))
      .finally(() => latest() && setBusy(false))
  }, [flow.path, suggestions])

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

  const found = question && suggestions?.[question.id]
  const Wrapper = suggestions ? 'div' : 'main' // inside another page it is not the main content

  function submit(event) {
    event.preventDefault()
    if (!choice) {
      setError('Choose one answer to continue.')
      return
    }
    load([...steps, { id: question.id, value: choice }])
  }

  return (
    <Wrapper className={citation ? 'layout app-sheet-open' : 'layout'}>
      <section className={`classify bubble guided-${flow.path}`} aria-label={flow.title} aria-busy={busy} lang={hindi ? 'hi' : undefined}>
        {hindi && <p className="status-note">{MACHINE_NOTE}</p>}
        {!reply && busy && <p className="loading">{t('Loading the first question')}</p>}

        {question && (
          <form onSubmit={submit} className="classify-form">
            <p className="who">
              {t('Question')} {steps.length + 1}
            </p>
            <fieldset>
              <legend ref={heading} tabIndex={-1}>
                {t(question.text)}
              </legend>
              {question.help && <p className="muted">{t(question.help)}</p>}
              {found && (
                <div className="from-pdf">
                  <p>
                    {t(
                      found.option
                        ? 'Pre-selected from your PDF. Check it before you continue.'
                        : 'These lines of your PDF may help. Nothing is pre-selected.',
                    )}
                  </p>
                  <PdfLines lines={found.evidence} language={language} />
                </div>
              )}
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
                  <span>{t(option.label)}</span>
                </label>
              ))}
            </fieldset>
            <button type="submit" className="button button-primary" disabled={busy}>
              {t('Continue')}
            </button>
          </form>
        )}

        {reply && reply.status !== 'need_more' && (
          <div className="classify-result">
            <p className="who">{t('Result')}</p>
            <h2 ref={heading} tabIndex={-1}>
              {t(resultTitle(reply))}
            </h2>
            {reply.notices.map((note) => (
              <p className="status-note" key={note}>
                {t('Status note:')} {t(note)}
              </p>
            ))}
            {reply.reason && <p>{t(reply.reason)}</p>}
            {TOPICS.map(({ id, title }) => {
              const items = byTopic(reply.statements, id)
              if (!items.length) return null
              return (
                <section key={id}>
                  <h3>{t(title)}</h3>
                  <ul>
                    {items.map((s) => (
                      <li key={`${s.doc_id}-${s.page}-${s.text}`}>
                        {t(s.text)}{' '}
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
            <TrustBlock escalation={reply.escalation} pointers={reply.pointers} language={language} />
            <p className="bubble-disclaimer">{t(reply.disclaimer)}</p>
          </div>
        )}

        {error && (
          <p className="error-text" role="alert">
            {t(error)}
          </p>
        )}
        <div className="classify-actions">
          {steps.length > 0 && (
            <>
              <button type="button" className="button" disabled={busy} onClick={() => load(steps.slice(0, -1))}>
                {t('Previous question')}
              </button>
              <button type="button" className="button" disabled={busy} onClick={() => load([])}>
                {t('Start again')}
              </button>
            </>
          )}
          {!question && !reply && !busy && (
            <button type="button" className="button" onClick={() => load(steps)}>
              {t('Try again')}
            </button>
          )}
        </div>
      </section>
      <SourcePanel citation={citation} onClose={close} headingRef={panelHeading} />
    </Wrapper>
  )
}
