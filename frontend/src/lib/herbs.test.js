import assert from 'node:assert/strict'
import { test } from 'node:test'
import { leafPath } from '../components/herbs/leaf.js'
import { HERB_NAMES, herbsFor } from './herbs.js'
import { PAGES } from './route.js'

test('every page has two different known herbs; an unknown page gets those of the home page', () => {
  for (const page of PAGES) {
    const pair = herbsFor(page)
    assert.equal(pair.length, 2, page)
    assert.notEqual(pair[0], pair[1], page)
    assert.ok(pair.every((name) => HERB_NAMES.includes(name)), page)
  }
  assert.deepEqual(herbsFor('nowhere'), herbsFor('home'))
})

test('a leaf outline is closed, starts at the stalk and stays within its length and width', () => {
  for (const teeth of [0, 6]) {
    const d = leafPath(60, 30, teeth)
    assert.match(d, /^M0 0/)
    assert.match(d, /Z$/)
    const numbers = d.match(/-?\d+(\.\d+)?/g).map(Number)
    assert.ok(numbers.every((n) => Number.isFinite(n) && n >= -19 && n <= 63), d)
  }
})
