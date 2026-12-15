import { test } from 'node:test'
import assert from 'node:assert/strict'
import { cacheLine, tokenLine } from './tokens.js'

test('token line shows before, after and the cut', () => {
  assert.equal(tokenLine({ prompt: 1953, prompt_before_pruning: 2348 }), 'Context: 2,348 → 1,953 tokens (−17%)')
})

test('token line with nothing removed', () => {
  assert.equal(tokenLine({ prompt: 900, prompt_before_pruning: 900 }), 'Context: 900 → 900 tokens (−0%)')
})

test('cache line names the similarity', () => {
  assert.match(cacheLine({ kind: 'semantic', similarity: 0.9612 }), /similarity 0\.96\)/)
})
