import { test } from 'node:test'
import assert from 'node:assert/strict'
import { cacheLine, savingsLine, sessionSavings, tokenLine } from './tokens.js'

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
