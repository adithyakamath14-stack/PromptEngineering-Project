import { useState } from 'react'
import { LANGUAGES } from '../lib/labels.js'

const CONSENT_NEEDED = 'Tick the first box to continue. Without it, questions cannot be sent.'

function Notice({ notice, language, onLanguage }) {
  const text = notice.text[language]
  return (
    <>
      <fieldset className="segmented">
        <legend>Notice language</legend>
        <div>
          {LANGUAGES.map((l) => (
            <label key={l.value} lang={l.value}>
              <input
                type="radio"
                name="notice-language"
                value={l.value}
                checked={language === l.value}
                onChange={() => onLanguage(l.value)}
              />
              <span>{l.label}</span>
            </label>
          ))}
        </div>
      </fieldset>
      <div className="notice-text" lang={language}>
        <h2>{text.title}</h2>
        {text.sections.map((s) => (
          // the account section has no Hindi translation yet, so it is marked as English
          <section key={s.heading} lang={s.heading.startsWith('Accounts') ? 'en' : undefined}>
            <h3>{s.heading}</h3>
            <ul>
              {s.items.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </section>
        ))}
      </div>
      <ul className="link-list">
        {notice.links.map((l) => (
          <li key={l.url}>
            <a href={l.url} target="_blank" rel="noopener noreferrer">
              {l.title} (new tab)
            </a>
          </li>
        ))}
      </ul>
    </>
  )
}

// FR-P1. Before consent: the notice and two unticked boxes. Afterwards: change the choice, delete or withdraw.
export default function PrivacyPanel({ notice, choices, onAgree, onStore, onDelete, onWithdraw, onClose, headingRef }) {
  const [language, setLanguage] = useState('en')
  const [agree, setAgree] = useState(false)
  const [store, setStore] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [deleting, setDeleting] = useState(false)
  const consented = choices.version === notice.version
  const text = notice.text[language]

  function submit(event) {
    event.preventDefault()
    if (!agree) {
      setError(CONSENT_NEEDED)
      return
    }
    onAgree(store)
  }

  async function remove() {
    setDeleting(true)
    setMessage('')
    setMessage(await onDelete())
    setDeleting(false)
  }

  return (
    <section className="privacy" aria-label="Privacy notice and choices" tabIndex={-1} ref={headingRef}>
      {!consented && choices.version && (
        <p className="status-note" role="alert">
          The privacy notice has changed since you accepted it. Please read it again.
        </p>
      )}
      <Notice notice={notice} language={language} onLanguage={setLanguage} />
      {consented ? (
        <div className="privacy-choices">
          <label className="choice" lang={language}>
            <input type="checkbox" checked={choices.store} onChange={(e) => onStore(e.target.checked)} />
            <span>{text.store}</span>
          </label>
          <div className="classify-actions">
            <button type="button" className="button button-primary" onClick={onClose}>
              Return to questions
            </button>
            <button type="button" className="button" onClick={remove} disabled={deleting || !choices.ids.length}>
              Delete my stored questions ({choices.ids.length})
            </button>
            <button type="button" className="button" onClick={onWithdraw}>
              Withdraw consent
            </button>
          </div>
        </div>
      ) : (
        <form className="privacy-choices" onSubmit={submit} noValidate>
          <label className="choice" lang={language}>
            <input
              type="checkbox"
              checked={agree}
              aria-invalid={error ? 'true' : undefined}
              aria-describedby={error ? 'consent-error' : undefined}
              onChange={(e) => {
                setAgree(e.target.checked)
                setError('')
              }}
            />
            <span>{text.consent}</span>
          </label>
          <label className="choice" lang={language}>
            <input type="checkbox" checked={store} onChange={(e) => setStore(e.target.checked)} />
            <span>{text.store}</span>
          </label>
          {error && (
            <p id="consent-error" className="error-text" role="alert">
              {error}
            </p>
          )}
          <div className="classify-actions">
            <button type="submit" className="button button-primary">
              Agree and continue
            </button>
            {choices.ids.length > 0 && (
              <button type="button" className="button" onClick={remove} disabled={deleting}>
                Delete my stored questions ({choices.ids.length})
              </button>
            )}
          </div>
        </form>
      )}
      <p className="muted" role="status">
        {message}
      </p>
    </section>
  )
}
