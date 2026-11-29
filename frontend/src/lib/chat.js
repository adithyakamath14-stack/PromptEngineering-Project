// Conversation state (pure functions, no React) - see docs/ui_wireframe.md "States".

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
  // The privacy notice changed since it was accepted (e.g. the server was restarted with new settings).
  if (status === 403 && body?.error === 'consent_required') return { kind: 'consent', message: body.message }
  // 503 llm_unavailable still carries the retrieved passages: show them.
  if (status === 503 && body?.citations?.length) return { kind: 'done' }
  if (status === 400) return { kind: 'invalid', message: body?.message || 'That question could not be sent.' }
  return { kind: 'error', message: body?.message || 'The server could not answer.' }
}

// An exchange has one reply per requested jurisdiction: { id, question, filters, replies: [reply] } with
// reply = { jurisdiction, request, phase: 'loading' | 'done' | 'error', status?, body?, message? }.
export function chatReducer(exchanges, action) {
  const updateReply = (changes) =>
    exchanges.map((x) =>
      x.id !== action.id
        ? x
        : {
            ...x,
            replies: x.replies.map((r) => (r.jurisdiction === action.jurisdiction ? { ...r, ...changes } : r)),
          },
    )
  switch (action.type) {
    case 'asked':
      return [
        ...exchanges,
        {
          id: action.id,
          question: action.question,
          filters: action.filters,
          replies: action.requests.map((request) => ({
            jurisdiction: request.jurisdiction,
            request,
            phase: 'loading',
          })),
        },
      ]
    case 'answered':
      return updateReply({ phase: 'done', status: action.status, body: action.body, message: undefined })
    case 'failed':
      return updateReply({ phase: 'error', message: action.message })
    case 'retried':
      return updateReply({ phase: 'loading', message: undefined })
    case 'removed':
      return exchanges.filter((x) => x.id !== action.id)
    default:
      return exchanges
  }
}

/** 'loading' while any reply is pending, then 'done' if any reply arrived, else 'error'. */
export function exchangePhase(exchange) {
  if (!exchange) return undefined
  if (exchange.replies.some((r) => r.phase === 'loading')) return 'loading'
  return exchange.replies.some((r) => r.phase === 'done') ? 'done' : 'error'
}
