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
