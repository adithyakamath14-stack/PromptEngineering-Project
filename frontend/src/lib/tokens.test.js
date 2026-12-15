import { test } from 'node:test'
import assert from 'node:assert/strict'
import { cacheLine, prunedPassage, savingsLine, sessionSavings, tokenLine } from './tokens.js'

test('token line shows before, after and the cut', () => {
  assert.equal(tokenLine({ prompt: 1953, prompt_before_pruning: 2348 }), 'Context: 2,348 → 1,953 tokens (−17%)')
})

test('token line with nothing removed', () => {
  assert.equal(tokenLine({ prompt: 900, prompt_before_pruning: 900 }), 'Context: 900 → 900 tokens (−0%)')
})

test('cache line names the similarity', () => {
  assert.match(cacheLine({ kind: 'semantic', similarity: 0.9612 }), /similarity 0\.96\)/)
})

test('session savings add up pruning and cache hits, and are null with both features off', () => {
  const done = (body) => ({ phase: 'done', body })
  const exchanges = [
    { replies: [done({ tokens: { prompt: 1953, prompt_before_pruning: 2348 } }), { phase: 'loading' }] },
    { replies: [done({ cache: { kind: 'semantic', similarity: 0.97 } }), done({})] },
  ]
  const s = sessionSavings(exchanges)
  assert.deepEqual(s, { tokens: 395, reused: 1 })
  assert.equal(savingsLine(s), 'This session: 395 prompt tokens saved by pruning · 1 answer reused without a new request')
  assert.equal(sessionSavings([{ replies: [done({}), { phase: 'error' }] }]), null)
})

test('pruned passage: sentences and a note, or null when the passage was sent whole', () => {
  const p = prunedPassage({ sentences: [{ text: 'Kept.', sent: true }, { text: 'Cut.', sent: false }] })
  assert.equal(p.sentences.length, 2)
  assert.equal(p.note, 'Greyed sentences were left out of the request to the model (1 of 2 sentences sent).')
  assert.equal(prunedPassage({ snippet: 'x' }), null)
  assert.equal(prunedPassage({ sentences: [] }), null)
})
