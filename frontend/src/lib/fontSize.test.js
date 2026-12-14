import assert from 'node:assert/strict'
import { test } from 'node:test'
import { FONT_SIZES, loadFontSize, pixelsFor, saveFontSize } from './fontSize.js'

const memory = () => {
  const data = {}
  return { getItem: (k) => data[k] ?? null, setItem: (k, v) => { data[k] = String(v) } }
}

test('the size is remembered and defaults to normal', () => {
  const storage = memory()
  assert.equal(loadFontSize(storage), 'normal')
  saveFontSize('large', storage)
  assert.equal(loadFontSize(storage), 'large')
})

test('an unknown stored value or blocked storage gives normal', () => {
  const storage = memory()
  storage.setItem('ipsakti.fontsize', 'huge')
  assert.equal(loadFontSize(storage), 'normal')
  const blocked = { getItem: () => { throw new Error('blocked') }, setItem: () => { throw new Error('blocked') } }
  assert.equal(loadFontSize(blocked), 'normal')
  assert.doesNotThrow(() => saveFontSize('small', blocked))
})

test('sizes grow from small to large', () => {
  const px = FONT_SIZES.map((s) => pixelsFor(s.id))
  assert.deepEqual(px, [...px].sort((a, b) => a - b))
  assert.equal(pixelsFor('nonsense'), 16)
})
