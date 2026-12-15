import assert from 'node:assert/strict'
import { test } from 'node:test'
import { MACHINE_NOTE, toHindi, translator } from './hindi.js'

const DEVANAGARI = /[ऀ-ॿ]/

test('English is untouched unless Hindi is chosen', () => {
  assert.equal(translator('en')('Result'), 'Result')
  assert.match(translator('hi')('Result'), DEVANAGARI)
  assert.match(MACHINE_NOTE, DEVANAGARI)
})

test('unknown text stays in English, and empty text stays empty', () => {
  assert.equal(toHindi('Something new.'), 'Something new.')
  assert.equal(toHindi(''), '')
  assert.equal(toHindi(undefined), undefined)
})

test('a reason joined to the closing sentence is translated in both parts', () => {
  const joined =
    'The route of administration decides which definitions can apply. The category cannot be determined from ' +
    'these answers and the documents in this system. Check with the relevant licensing authority or a qualified ' +
    'regulatory professional.'
  const hindi = toHindi(joined)
  assert.match(hindi, DEVANAGARI)
  assert.doesNotMatch(hindi, /route of administration|cannot be determined/)
})
