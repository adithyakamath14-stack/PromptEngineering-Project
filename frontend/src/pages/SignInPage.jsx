import { useEffect, useRef, useState } from 'react'
import JarStage from '../components/jar-pour/JarStage.jsx'
import { stageStatus, vesselForPage } from '../components/jar-pour/stage.js'
import { useAuth } from '../lib/auth.js'
import { MAX_PASSWORD, MIN_PASSWORD, formErrors } from '../lib/authForm.js'
import { hashFor } from '../lib/route.js'

const TABS = [
  { page: 'signin', label: 'Sign in' },
  { page: 'register', label: 'Create account' },
]
const EMPTY = { email: '', password: '', consent: false }

function Field({ id, label, error, hint, action, ...input }) {
  const describedBy = [hint && `${id}-hint`, error && `${id}-error`].filter(Boolean).join(' ') || undefined
  return (
    <div className="form-field">
      <label htmlFor={id}>{label}</label>
      <div className="field-row">
        <input id={id} aria-invalid={error ? 'true' : undefined} aria-describedby={describedBy} {...input} />
        {action}
      </div>
      {hint && (
        <p id={`${id}-hint`} className="muted">
          {hint}
        </p>
      )}
      {error && (
        <p id={`${id}-error`} className="error-text">
          {error}
        </p>
      )}
    </div>
  )
}

// One form, for signing in or (`registering`) creating an account. `notice` is the privacy notice; registration
// needs its version. The three callbacks tell the page what happened, for the jar beside the form.
function AuthForm({ registering, notice, onOpenPrivacy, onBusy, onFailed, onSucceeded }) {
  const { signIn, register } = useAuth()
  const [values, setValues] = useState(EMPTY)
  const [errors, setErrors] = useState({})
  const [failure, setFailure] = useState('')
  const [busy, setBusy] = useState(false)
  const [shown, setShown] = useState(false) // password in clear
  const form = useRef(null)
  const section = notice?.text.en.sections.find((s) => s.heading === 'Accounts')
  const problems = Object.entries(errors).filter(([, message]) => message)

  const set = (name) => (event) => {
    const value = event.target.type === 'checkbox' ? event.target.checked : event.target.value
    setValues((v) => ({ ...v, [name]: value }))
    setErrors((e) => ({ ...e, [name]: undefined }))
    setFailure('')
    onFailed(false)
  }

  async function submit(event) {
    event.preventDefault()
    const found = formErrors(values, registering)
    setErrors(found)
    setFailure('')
    onFailed(false)
    const first = Object.keys(found)[0]
    if (first) {
      form.current.elements[first]?.focus()
      return
    }
    setBusy(true)
    onBusy(true)
    const message = registering
      ? await register(values.email.trim(), values.password, notice.version)
      : await signIn(values.email.trim(), values.password)
    if (message) {
      setBusy(false)
      onBusy(false)
      setFailure(message)
      onFailed(true)
    } else {
      onSucceeded()
    }
  }

  const action = registering ? 'Create account' : 'Sign in'
  return (
    <form ref={form} className="auth-form" onSubmit={submit} noValidate aria-busy={busy}>
      {(failure || problems.length > 0) && (
        <div className="error-summary" role="alert">
          {failure || (
            <>
              <p>Check these before continuing:</p>
              <ul>
                {problems.map(([name, message]) => (
                  <li key={name}>
                    <button type="button" className="link-button" onClick={() => form.current.elements[name]?.focus()}>
                      {message}
                    </button>
                  </li>
                ))}
              </ul>
            </>
          )}
        </div>
      )}
      <Field
        id="auth-email"
        name="email"
        label="Email"
        type="email"
        autoComplete="email"
        maxLength={254}
        value={values.email}
        onChange={set('email')}
        error={errors.email}
      />
      <Field
        id="auth-password"
        name="password"
        label="Password"
        type={shown ? 'text' : 'password'}
        autoComplete={registering ? 'new-password' : 'current-password'}
        autoCapitalize="none"
        spellCheck={false}
        maxLength={MAX_PASSWORD}
        value={values.password}
        onChange={set('password')}
        error={errors.password}
        hint={registering ? `${MIN_PASSWORD} to ${MAX_PASSWORD} characters. There is no password reset.` : undefined}
        action={
          <button type="button" className="button" aria-pressed={shown} aria-controls="auth-password" onClick={() => setShown(!shown)}>
            Show<span className="visually-hidden"> password</span>
          </button>
        }
      />
      {registering && (
        <>
          <details className="account-notice">
            <summary>Privacy notice: what is stored about accounts</summary>
            <ul>
              {(section?.items ?? []).map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
            <button type="button" className="link-button" onClick={onOpenPrivacy} disabled={!notice}>
              Read the full privacy notice
            </button>
          </details>
          <label className="choice">
            <input
              type="checkbox"
              name="consent"
              checked={values.consent}
              onChange={set('consent')}
              aria-invalid={errors.consent ? 'true' : undefined}
              aria-describedby={errors.consent ? 'auth-consent-error' : undefined}
            />
            <span>
              I am 18 or older, I have read the account section of the privacy notice above, and I agree to my email
              address being stored so that I can sign in.
            </span>
          </label>
          {errors.consent && (
            <p id="auth-consent-error" className="error-text">
              {errors.consent}
            </p>
          )}
        </>
      )}
      <button type="submit" className="button button-primary" disabled={busy || (registering && !section)}>
        {busy ? 'Please wait…' : action}
      </button>
      {registering && !section && <p className="muted">Loading the privacy notice.</p>}
    </form>
  )
}

// Pattern: form (sign in). Two tabs, each with its own address, and a decorative jar that mirrors the form.
export default function SignInPage({ registering = false, notice, onOpenPrivacy }) {
  const { status } = useAuth()
  const page = registering ? 'register' : 'signin'
  const [busy, setBusy] = useState(false)
  const [sealing, setSealing] = useState(false)
  const [failedOn, setFailedOn] = useState(null) // the tab whose last attempt failed
  const tabs = useRef([])
  const title = useRef(null)
  const ready = status !== 'loading'

  // On a phone the site header fills the first screen, so open the page at its title, with the form in view.
  useEffect(() => {
    if (ready && window.matchMedia('(max-width: 639px)').matches) title.current?.scrollIntoView({ block: 'start' })
  }, [ready])

  if (status === 'loading') return <p className="loading">Checking whether you are signed in</p>
  // while an attempt is running the page stays, so that the jar can close before moving on
  if (status === 'signed-in' && !busy) {
    return (
      <div className="page">
        <h1>You are signed in</h1>
        <p>
          <a href={hashFor('account')}>Go to your account</a> · <a href={hashFor('ask')}>Ask a question</a>
        </p>
      </div>
    )
  }

  const open = (index) => {
    window.location.hash = hashFor(TABS[index].page)
  }

  function onTabKey(event, index) {
    const step = { ArrowRight: 1, ArrowLeft: -1 }[event.key]
    if (!step || busy) return
    event.preventDefault()
    const next = (index + step + TABS.length) % TABS.length
    tabs.current[next].focus()
    open(next)
  }

  return (
    <div className="page auth-page">
      <h1 ref={title}>{registering ? 'Create account' : 'Sign in'}</h1>
      <p className="muted">An account is optional: everything on this site works without one.</p>
      <div className="auth-columns">
        <div className="auth-card">
          <div className="auth-tabs" role="tablist" aria-label="Sign in or create an account">
            {TABS.map((tab, i) => (
              <button
                key={tab.page}
                ref={(node) => {
                  tabs.current[i] = node
                }}
                type="button"
                role="tab"
                id={`tab-${tab.page}`}
                className="auth-tab"
                aria-selected={tab.page === page}
                aria-controls="auth-panel"
                tabIndex={tab.page === page ? 0 : -1}
                disabled={busy && tab.page !== page}
                onClick={() => open(i)}
                onKeyDown={(event) => onTabKey(event, i)}
              >
                {tab.label}
              </button>
            ))}
          </div>
          <div id="auth-panel" role="tabpanel" aria-labelledby={`tab-${page}`}>
            <AuthForm
              key={page}
              registering={registering}
              notice={notice}
              onOpenPrivacy={onOpenPrivacy}
              onBusy={setBusy}
              onFailed={(failed) => setFailedOn(failed ? page : null)}
              onSucceeded={() => setSealing(true)}
            />
            <p className="visually-hidden" role="status">
              {sealing ? 'Done. Opening your account.' : ''}
            </p>
          </div>
        </div>
        <JarStage
          vessel={vesselForPage(page)}
          status={stageStatus({ failed: failedOn === page, sealing })}
          onSealed={() => {
            window.location.hash = hashFor('account')
          }}
        />
      </div>
    </div>
  )
}
