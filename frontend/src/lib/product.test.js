import assert from 'node:assert/strict'
import { test } from 'node:test'
import { MAX_PDF_BYTES, filtersForTopic, validatePdf } from './product.js'

const file = (over = {}) => ({ name: 'product.pdf', type: 'application/pdf', size: 1000, ...over })

test('only a PDF of a sensible size is sent', () => {
  assert.equal(validatePdf(file()), '')
  assert.equal(validatePdf(file({ type: '', name: 'A.PDF' })), '')
  assert.match(validatePdf(undefined), /Choose/)
  assert.match(validatePdf(file({ name: 'a.docx', type: 'application/msword' })), /PDF/)
  assert.match(validatePdf(file({ size: 0 })), /empty/)
  assert.match(validatePdf(file({ size: MAX_PDF_BYTES + 1 })), /25 MB/)
})

test('a topic question takes its own filters and keeps the language', () => {
  const filters = { jurisdiction: 'ALL', category: 'patent', language: 'hi' }
  assert.deepEqual(filtersForTopic(filters, { jurisdiction: 'INTL', category: null }), {
    jurisdiction: 'INTL',
    category: '',
    language: 'hi',
  })
})
