// Phase 2: one line under an answer when context pruning was on (the API sends `tokens` only then).
export function tokenLine(tokens) {
  const { prompt, prompt_before_pruning: before } = tokens
  const cut = before > 0 ? Math.round((100 * (before - prompt)) / before) : 0
  return `Context: ${before.toLocaleString('en-IN')} → ${prompt.toLocaleString('en-IN')} tokens (−${cut}%)`
}
