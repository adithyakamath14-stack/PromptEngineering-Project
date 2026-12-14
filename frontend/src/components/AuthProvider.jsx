import { useCallback, useEffect, useMemo, useState } from 'react'
import { ACCOUNTS_FLAG, AuthContext, authRequest } from '../lib/auth.js'
import { failureMessage } from '../lib/authForm.js'

const RETRY_MS = 4_000

// Asks the server who is signed in. With the web flag off, or the server's accounts off (404), nothing changes.
export default function AuthProvider({ children, enabled = ACCOUNTS_FLAG }) {
  const [state, setState] = useState({ status: enabled ? 'loading' : 'disabled', user: null })

  useEffect(() => {
    if (!enabled) return undefined
    let timer
    let stopped = false
    function load() {
      authRequest('GET', 'me').then(({ status, body }) => {
        if (stopped) return
        if (status === 200 && body?.email) setState({ status: 'signed-in', user: body })
        else if (status === 401) setState({ status: 'anonymous', user: null })
        else if (status === 404) setState({ status: 'disabled', user: null })
        else timer = setTimeout(load, RETRY_MS) // the server is not up yet
      })
    }
    load()
    return () => {
      stopped = true
      clearTimeout(timer)
    }
  }, [enabled])

  // Each action resolves to '' on success, otherwise the message to show.
  const submit = useCallback(async (path, body) => {
    const reply = await authRequest('POST', path, body)
    if ((reply.status === 200 || reply.status === 201) && reply.body?.email) {
      setState({ status: 'signed-in', user: reply.body })
      return ''
    }
    return failureMessage(reply.status, reply.body)
  }, [])

  const leave = useCallback(async (method, path) => {
    const reply = await authRequest(method, path)
    // 401: the session had already ended, so the user is signed out either way
    if (reply.status !== 200 && reply.status !== 401) return failureMessage(reply.status, reply.body)
    setState({ status: 'anonymous', user: null })
    return reply.status === 200 ? '' : failureMessage(reply.status, reply.body)
  }, [])

  const value = useMemo(
    () => ({
      ...state,
      signIn: (email, password) => submit('login', { email, password }),
      register: (email, password, consentVersion) =>
        submit('register', { email, password, consent_version: consentVersion }),
      signOut: () => leave('POST', 'logout'),
      deleteAccount: () => leave('DELETE', 'account'),
    }),
    [state, submit, leave],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
