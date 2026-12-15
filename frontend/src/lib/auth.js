// Optional accounts (SRS FR-U). The address is relative: /api is served by the page's own server (vite proxy in
// development, a reverse proxy in deployment), so the session cookie is same-origin and script cannot read it.
import { createContext, useContext } from 'react'

export const ACCOUNTS_FLAG = import.meta.env?.VITE_AUTH_ENABLED === '1'

/** Resolves to { status, body }; status 0 when no reply arrived. */
export async function authRequest(method, path, body) {
  try {
    const response = await fetch(`/api/auth/${path}`, {
      method,
      headers: { 'X-Requested-With': 'ipsakti', ...(body && { 'Content-Type': 'application/json' }) },
      body: body ? JSON.stringify(body) : undefined,
      signal: AbortSignal.timeout(20_000),
    })
    return { status: response.status, body: await response.json().catch(() => null) }
  } catch {
    return { status: 0, body: null }
  }
}

// status: 'disabled' | 'loading' | 'anonymous' | 'signed-in'
export const AuthContext = createContext({ status: 'disabled', user: null })

export const useAuth = () => useContext(AuthContext)
