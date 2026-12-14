import { useEffect, useRef, useState } from 'react'
import { useAuth } from '../lib/auth.js'
import { hashFor } from '../lib/route.js'

// The signed-in user's account: what is stored, sign out, delete. `storedCount` and `onDeleteStored` concern the
// questions this browser stored with the separate, optional consent (they are not linked to the account).
export default function AccountPage({ storedCount, onDeleteStored }) {
  const { status, user, signOut, deleteAccount } = useAuth()
  const [confirming, setConfirming] = useState(false)
  const [alsoStored, setAlsoStored] = useState(false)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [deleted, setDeleted] = useState('')
  const confirmHeading = useRef(null)

  useEffect(() => {
    if (confirming) confirmHeading.current?.focus()
  }, [confirming])

  async function remove() {
    setBusy(true)
    setMessage('')
    const stored = alsoStored && storedCount > 0 ? await onDeleteStored() : ''
    const failure = await deleteAccount()
    setBusy(false)
    if (failure) setMessage(failure)
    else setDeleted(`Your account has been deleted. ${stored}`.trim())
  }

  if (deleted) {
    return (
      <div className="page">
        <h1>Account deleted</h1>
        <p role="status">{deleted}</p>
        <p>
          <a href={hashFor('home')}>Go to the home page</a>
        </p>
      </div>
    )
  }
  if (status === 'loading') return <p className="loading">Checking whether you are signed in</p>
  if (status !== 'signed-in') {
    return (
      <div className="page">
        <h1>Account</h1>
        <p>
          You are not signed in. <a href={hashFor('signin')}>Sign in</a> or <a href={hashFor('register')}>create an account</a>.
        </p>
      </div>
    )
  }

  return (
    <div className="page">
      <h1>Account</h1>
      <dl className="account-details">
        <dt>Email</dt>
        <dd>{user.email}</dd>
        <dt>Created</dt>
        <dd>{user.created_at.slice(0, 10)}</dd>
      </dl>
      <p className="muted">
        We store your email address, a one-way hash of your password and the date above. Your questions are not linked
        to your account.
      </p>
      <div className="classify-actions">
        <button type="button" className="button" onClick={async () => setMessage(await signOut())}>
          Sign out
        </button>
        {!confirming && (
          <button type="button" className="button" onClick={() => setConfirming(true)}>
            Delete my account
          </button>
        )}
      </div>
      {confirming && (
        <section className="confirm-delete" aria-labelledby="confirm-delete-title">
          <h2 id="confirm-delete-title" ref={confirmHeading} tabIndex={-1}>
            Delete the account for {user.email}?
          </h2>
          <p>This removes the email address, the password hash and every sign-in. It cannot be undone.</p>
          {storedCount > 0 && (
            <label className="choice">
              <input type="checkbox" checked={alsoStored} onChange={(e) => setAlsoStored(e.target.checked)} />
              <span>Also delete the {storedCount} stored question(s) from this browser</span>
            </label>
          )}
          <div className="classify-actions">
            <button type="button" className="button button-danger" onClick={remove} disabled={busy}>
              {busy ? 'Deleting…' : 'Yes, delete my account'}
            </button>
            <button type="button" className="button" onClick={() => setConfirming(false)} disabled={busy}>
              Keep my account
            </button>
          </div>
        </section>
      )}
      {message && (
        <p className="error-text" role="alert">
          {message}
        </p>
      )}
    </div>
  )
}
