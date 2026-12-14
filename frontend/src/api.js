// Calls to the FastAPI backend (docs/SRS.md section 6).
// ask(request) takes a request body from lib/request.js and resolves to { status, body } for every HTTP reply, including 400/500/503, and rejects only when no
// reply arrives (server down, blocked, or slower than the timeout). body is null if the reply is not JSON.

export const API_URL = (import.meta.env.VITE_API_URL || 'http://127.0.0.1:8001').replace(/\/+$/, '')

// The backend may try two models twice with a 20 s limit each before giving up, so wait a little longer.
const ASK_TIMEOUT_MS = 100_000
// A Hindi question needs up to three model calls (translate, answer, translate back).
const TRANSLATED_TIMEOUT_MS = 200_000
const HEALTH_TIMEOUT_MS = 5_000

async function readJson(response) {
  try {
    return await response.json()
  } catch {
    return null
  }
}

export async function ask(request) {
  const translated = request.language === 'hi' || /[\u0900-\u097F]/.test(request.question)
  const response = await fetch(`${API_URL}/ask`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(request),
    signal: AbortSignal.timeout(translated ? TRANSLATED_TIMEOUT_MS : ASK_TIMEOUT_MS),
  })
  return { status: response.status, body: await readJson(response) }
}

/** POST /classify or /abs with the answers given so far; resolves like ask(). */
export async function guided(path, answers) {
  const response = await fetch(`${API_URL}/${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ answers }),
    signal: AbortSignal.timeout(HEALTH_TIMEOUT_MS * 4),
  })
  return { status: response.status, body: await readJson(response) }
}

/** POST /analyze: the PDF itself is the body. Resolves like ask(). */
export async function analyzePdf(file, consentVersion) {
  const response = await fetch(`${API_URL}/analyze?consent_version=${encodeURIComponent(consentVersion)}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/pdf' },
    body: file,
    signal: AbortSignal.timeout(HEALTH_TIMEOUT_MS * 12),
  })
  return { status: response.status, body: await readJson(response) }
}

/** The privacy notice (GET /privacy), or null if it cannot be read. */
export async function getNotice() {
  try {
    const response = await fetch(`${API_URL}/privacy`, { signal: AbortSignal.timeout(HEALTH_TIMEOUT_MS) })
    const body = await readJson(response)
    return response.ok && body?.version && body.text?.en && body.text?.hi ? body : null
  } catch {
    return null
  }
}

/** Delete stored question texts; resolves to the number deleted, rejects if the server did not confirm. */
export async function eraseStored(ids) {
  let erased = 0
  for (let i = 0; i < ids.length; i += 100) {
    const response = await fetch(`${API_URL}/privacy/erase`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ids: ids.slice(i, i + 100) }),
      signal: AbortSignal.timeout(HEALTH_TIMEOUT_MS * 4),
    })
    const body = await readJson(response)
    if (!response.ok || typeof body?.erased !== 'number') throw new Error('not erased')
    erased += body.erased
  }
  return erased
}

/** The /health body when the service is ready, otherwise null. */
export async function getHealth() {
  try {
    const response = await fetch(`${API_URL}/health`, { signal: AbortSignal.timeout(HEALTH_TIMEOUT_MS) })
    const body = await readJson(response)
    return response.ok && body?.status === 'ok' ? body : null
  } catch {
    return null
  }
}

// The two lists below do not change while the page is open, so each is fetched once per visit to the site.
const cached = new Map()
function once(path) {
  if (!cached.has(path)) {
    const request = fetch(`${API_URL}${path}`, { signal: AbortSignal.timeout(HEALTH_TIMEOUT_MS * 2) })
      .then(async (response) => {
        const body = await readJson(response)
        if (!response.ok || !Array.isArray(body)) throw new Error(`${path} failed`)
        return body
      })
      .catch((error) => {
        cached.delete(path) // try again next time
        throw error
      })
    cached.set(path, request)
  }
  return cached.get(path)
}

/** GET /sources: the verified documents, with the status notice of each. */
export const getSources = () => once('/sources')

/** GET /links: verified official links (search portals, registries, TKDL). */
export const getLinks = () => once('/links')
