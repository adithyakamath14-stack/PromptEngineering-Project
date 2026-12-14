import { useCallback, useEffect, useRef, useState } from 'react'
import CitationChip from '../components/CitationChip.jsx'
import GuidedPanel from '../components/GuidedPanel.jsx'
import PdfLines from '../components/PdfLines.jsx'
import SourcePanel from '../components/SourcePanel.jsx'
import { analyzePdf } from '../api.js'
import { citationKey } from '../lib/answer.js'
import { FLOWS } from '../lib/guided.js'
import { MACHINE_NOTE, translator } from '../lib/hindi.js'
import { validatePdf } from '../lib/product.js'
import { hashFor } from '../lib/route.js'

const CLASSIFY = FLOWS.find((flow) => flow.path === 'classify')
const NETWORK_ERROR = 'Could not reach the server. Check that it is running and try again.'

// FR-D: choose a PDF, get what it says and what to check. No language model reads the file.
export default function ProductPage({ active, language, consentVersion, onOpenPrivacy, onAsk, onConsentExpired }) {
  const t = translator(language)
  const hindi = language === 'hi'
  const [report, setReport] = useState(null) // { id, name, body }
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [selected, setSelected] = useState(null) // { topic, key }
  const count = useRef(0)
  const trigger = useRef(null)
  const panelHeading = useRef(null)
  const reportHeading = useRef(null)

  async function submit(event) {
    event.preventDefault()
    const file = new FormData(event.currentTarget).get('pdf')
    const problem = validatePdf(file?.name ? file : undefined)
    if (problem) {
      setError(problem)
      return
    }
    setBusy(true)
    setError('')
    setReport(null)
    setSelected(null)
    try {
      const { status, body } = await analyzePdf(file, consentVersion)
      if (status === 200 && body?.topics) {
        setReport({ id: ++count.current, name: file.name, body })
      } else {
        if (body?.error === 'consent_required') onConsentExpired()
        setError(body?.message || 'The server could not read this file. Please try again.')
      }
    } catch {
      setError(NETWORK_ERROR)
    }
    setBusy(false)
  }

  useEffect(() => {
    if (report) reportHeading.current?.focus()
  }, [report])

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

  const citation = report?.body.topics
    .find((t) => t.id === selected?.topic)
    ?.citations.find((c) => citationKey(c.doc_id, c.page) === selected.key)

  return (
    <div className={citation ? 'page product app-sheet-open' : 'page product'}>
      <section aria-labelledby="product-title">
        <h1 id="product-title">Check a product description</h1>
        <p>Upload a PDF that describes your product. You get the lines that matter, with what to check for each.</p>
        <p className="muted">
          The file is read on this server only. It is not sent to Google or any language model, and it is not saved.
          English text, at most 100 pages and 25 MB. Scanned pages cannot be read.
        </p>
        {!consentVersion && (
          <p>
            <button type="button" className="button button-primary" onClick={onOpenPrivacy}>
              Read the privacy notice first
            </button>
          </p>
        )}
        <form className="upload-form" onSubmit={submit}>
          <label htmlFor="product-pdf">Product description (PDF)</label>
          <input
            id="product-pdf"
            name="pdf"
            type="file"
            accept="application/pdf,.pdf"
            disabled={!consentVersion || busy}
            aria-describedby={error ? 'product-error' : undefined}
            onChange={() => setError('')}
          />
          <button type="submit" className="button button-primary" disabled={!consentVersion || busy}>
            Check this PDF
          </button>
        </form>
        {busy && <p className="loading">Reading your PDF</p>}
        {error && (
          <p id="product-error" className="error-text" role="alert">
            {error}
          </p>
        )}
      </section>

      {report && (
        <>
          <section aria-labelledby="report-title">
            <h2 id="report-title" ref={reportHeading} tabIndex={-1}>
              {t('Report for')} {report.name}
            </h2>
            {hindi && <p className="status-note">{MACHINE_NOTE}</p>}
            <p>
              {t('Pages read:')} {report.body.pages}.{' '}
              {t('This report matches words, so it can miss or misread things. A subject that is not listed has not been cleared.')}
            </p>
          </section>

          <section aria-labelledby="report-category">
            <h2 id="report-category">{t('1. Which category is the product?')}</h2>
            <p>{t('Answer each question. Where your PDF says something about it, the line is shown.')}</p>
            <GuidedPanel key={report.id} flow={CLASSIFY} active={active} suggestions={report.body.suggestions} language={language} />
          </section>

          <section aria-labelledby="report-topics">
            <h2 id="report-topics">{t('2. Points to check')}</h2>
            <div className="layout">
              <div className="conversation">
                {!report.body.topics.length && (
                  <p>
                    {t('No subject was recognised in this text.')} <a href={hashFor('ask')}>{t('Ask a question')}</a>
              </p>
                )}
                {report.body.topics.map((topic) => (
                  <article key={topic.id} className="bubble check-topic">
                    <h3>{t(topic.title)}</h3>
                    <p>{t(topic.note)}</p>
                    <PdfLines lines={topic.evidence} language={language} />
                    {topic.notices.map((note) => (
                      <p className="status-note" key={note}>
                        {t('Status note:')} {t(note)}
                      </p>
                    ))}
                    {topic.statements.length > 0 && (
                      <>
                        <h4>{t('From the official documents')}</h4>
                        <ul>
                          {topic.statements.map((s) => (
                            <li key={`${s.doc_id}-${s.page}-${s.text}`}>
                              {t(s.text)}{' '}
                              <CitationChip
                                docId={s.doc_id}
                                page={s.page}
                                active={selected?.topic === topic.id && selected.key === citationKey(s.doc_id, s.page)}
                                onSelect={(key, element) => {
                                  trigger.current = element
                                  setSelected({ topic: topic.id, key })
                                }}
                              />
                            </li>
                          ))}
                        </ul>
                      </>
                    )}
                    {topic.id === 'biological' && <a href={hashFor('abs')}>{t('Open the benefit-sharing checklist')}</a>}
                    <p className="muted">
                  {t('Question to ask:')} <span lang="en">{topic.question}</span>
                </p>
                    <button type="button" className="button" onClick={() => onAsk(topic)}>
                      {t('Put this on the question page')}
                    </button>
                  </article>
                ))}
                <p className="bubble-disclaimer">{t(report.body.disclaimer)}</p>
              </div>
              <SourcePanel citation={citation} onClose={close} headingRef={panelHeading} />
            </div>
          </section>
        </>
      )}
    </div>
  )
}
