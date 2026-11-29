// Conversation state (pure functions, no React) - see docs/ui_wireframe.md "States".
// An exchange is { id, question, phase: 'loading' | 'done' | 'error', status?, body?, message? }.

export const MAX_QUESTION = 1000

/** '' if the question can be sent, otherwise the message to show under the input. */
export function validateQuestion(text) {
  const question = (text || '').trim()
  if (!question) return 'Please enter a question.'
  if (question.length > MAX_QUESTION) return 'Please enter a question of up to 1,000 characters.'
  return ''
}

/** Maps an API response (SRS section 6) to what the UI should do with it. */
export function classifyResponse(status, body) {
  if (status === 200) {
    // Guard against something else listening on the API address.
    return typeof body?.answer === 'string' && Array.isArray(body.citations)
      ? { kind: 'done' }
      : { kind: 'error', message: 'The server sent a reply this page does not understand.' }
  }
  // 503 llm_unavailable still carries the retrieved passages: show them.
  if (status === 503 && body?.citations?.length) return { kind: 'done' }
  if (status === 400) return { kind: 'invalid', message: body?.message || 'That question could not be sent.' }
  return { kind: 'error', message: body?.message || 'The server could not answer.' }
}

export function chatReducer(exchanges, action) {
  const update = (changes) => exchanges.map((x) => (x.id === action.id ? { ...x, ...changes } : x))
  switch (action.type) {
    case 'asked':
      return [...exchanges, { id: action.id, question: action.question, phase: 'loading' }]
    case 'answered':
      return update({ phase: 'done', status: action.status, body: action.body, message: undefined })
    case 'failed':
      return update({ phase: 'error', message: action.message })
    case 'retried':
      return update({ phase: 'loading', message: undefined })
    case 'removed':
      return exchanges.filter((x) => x.id !== action.id)
    default:
      return exchanges
  }
}
