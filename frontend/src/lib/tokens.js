// Phase 2: one line under an answer when context pruning was on (the API sends `tokens` only then).
export function tokenLine(tokens) {
  const { prompt, prompt_before_pruning: before } = tokens
  const cut = before > 0 ? Math.round((100 * (before - prompt)) / before) : 0
  return `Context: ${before.toLocaleString('en-IN')} → ${prompt.toLocaleString('en-IN')} tokens (−${cut}%)`
}

// Phase 2: a semantic-cache hit (the API sends `cache` only then).
export function cacheLine(cache) {
  return `Reused answer: an earlier question with the same meaning (similarity ${cache.similarity.toFixed(2)}) was answered from the same documents, so no new request was sent to the model.`
}

// Phase 2: what this conversation saved. Only answers that carry `tokens` or `cache` count, so with both
// features off this is null and nothing is shown.
export function sessionSavings(exchanges) {
  let tokens = 0
  let reused = 0
  for (const x of exchanges) {
    for (const r of x.replies) {
      const body = r.phase === 'done' ? r.body : null
      if (body?.tokens) tokens += Math.max(0, body.tokens.prompt_before_pruning - body.tokens.prompt)
      if (body?.cache) reused += 1
    }
  }
  return tokens || reused ? { tokens, reused } : null
}

export function savingsLine({ tokens, reused }) {
  const parts = []
  if (tokens) parts.push(`${tokens.toLocaleString('en-IN')} prompt tokens saved by pruning`)
  if (reused) parts.push(`${reused} answer${reused === 1 ? '' : 's'} reused without a new request`)
  return `This session: ${parts.join(' · ')}`
}

// Phase 2: the cited passage in sentences when pruning shortened it (API `sentences`), else null.
export function prunedPassage(citation) {
  const sentences = Array.isArray(citation?.sentences) ? citation.sentences : []
  if (!sentences.length) return null
  const sent = sentences.filter((s) => s.sent).length
  return {
    sentences,
    note: `Greyed sentences were left out of the request to the model (${sent} of ${sentences.length} sentences sent).`,
  }
}
