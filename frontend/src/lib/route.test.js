import assert from 'node:assert/strict'
import { test } from 'node:test'
import { PAGES, hashFor, parseHash } from './route.js'

test('every page address parses back to itself', () => {
  for (const page of PAGES) assert.deepEqual(parseHash(hashFor(page)), { page, params: {} })
})

test('parameters survive the round trip, empty ones are dropped', () => {
  const hash = hashFor('sources', { q: 'trade mark & design', category: '' })
  assert.equal(hash, '#/sources?q=trade+mark+%26+design')
  assert.deepEqual(parseHash(hash), { page: 'sources', params: { q: 'trade mark & design' } })
})

test('empty and unknown addresses show the home page', () => {
  for (const hash of ['', '#', '#/', '#/nowhere', '#/ask/extra', undefined]) assert.equal(parseHash(hash).page, 'home')
})
