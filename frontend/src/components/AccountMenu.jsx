import { useState } from 'react'
import { useAuth } from '../lib/auth.js'
import { hashFor } from '../lib/route.js'

// Top bar: "Sign in", or the account link and "Sign out". Renders nothing when accounts are switched off.
export default function AccountMenu() {
  const { status, user, signOut } = useAuth()
  const [error, setError] = useState('')

  if (status === 'anonymous') {
    return (
      <a className="account-link" href={hashFor('signin')}>
        Sign in
      </a>
    )
  }
  if (status !== 'signed-in') return null
  return (
    <div className="account-menu">
      <a className="account-link" href={hashFor('account')} title={user.email}>
        Account
      </a>
      <button type="button" className="font-size-button" onClick={async () => setError(await signOut())}>
        Sign out
      </button>
      {error && (
        <span className="error-text" role="alert">
          {error}
        </span>
      )}
    </div>
  )
}
