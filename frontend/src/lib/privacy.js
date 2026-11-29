// Consent choices kept in this browser (FR-P1): which version of the notice was accepted, whether question text may
// be stored, and the reference numbers of stored questions (needed to delete them). No question text is kept here.
const KEY = 'ipsakti.privacy'
const MAX_IDS = 500
export const NO_CONSENT = { version: '', store: false, ids: [] }

// Storage can be blocked (private windows); the choices then last until the page is closed.
function storageOrNull(storage) {
  try {
    return storage ?? globalThis.localStorage ?? null
  } catch {
    return null
  }
}

export function loadChoices(storage) {
  try {
    const saved = JSON.parse(storageOrNull(storage)?.getItem(KEY))
    return {
      version: typeof saved?.version === 'string' ? saved.version : '',
      store: saved?.store === true,
      ids: Array.isArray(saved?.ids) ? saved.ids.filter((x) => typeof x === 'string').slice(-MAX_IDS) : [],
    }
  } catch {
    return NO_CONSENT
  }
}

export function saveChoices(choices, storage) {
  try {
    storageOrNull(storage)?.setItem(KEY, JSON.stringify(choices))
  } catch {
    // nothing to do: the choices stay in memory
  }
}

export const withId = (choices, id) => ({ ...choices, ids: [...choices.ids, id].slice(-MAX_IDS) })

/** The two /ask fields that carry the user's choices (docs/SRS.md section 6). */
export const consentFields = (choices) => ({
  consent_version: choices.version,
  ...(choices.store && { store_question: true }),
})
