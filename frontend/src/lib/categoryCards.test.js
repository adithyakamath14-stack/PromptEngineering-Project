import assert from 'node:assert/strict'
import { existsSync, readFileSync } from 'node:fs'
import { test } from 'node:test'
import { categoryCards, describe, scopeOf } from './categoryCards.js'
import { CATEGORIES } from './labels.js'

const doc = (doc_id, category, jurisdiction, doc_type, official_url = 'https://example.org') => ({
  doc_id, title: `Title ${doc_id}`, category, jurisdiction, doc_type, official_url,
})
const codes = CATEGORIES.map((c) => c.value).filter(Boolean)
const oneEach = codes.map((c, i) => doc(`X-${i}`, c, 'IN', 'act'))

test('one card for each category that has documents, in the order of the Ask filter', () => {
  const cards = categoryCards(oneEach)
  assert.deepEqual(cards.map((c) => c.id), codes)
  assert.deepEqual(cards.map((c) => c.name), CATEGORIES.filter((c) => c.value).map((c) => c.label))
  assert.equal(categoryCards([doc('A-1', 'patent', 'IN', 'act')]).length, 1)
  assert.deepEqual(categoryCards([]), [])
})

test('counts, scope, documents and description come from the data', () => {
  const [card] = categoryCards([
    doc('A-1', 'patent', 'IN', 'act'),
    doc('A-2', 'patent', 'IN', 'rules'),
    doc('A-3', 'patent', 'INTL', 'treaty', 'ftp://not-a-web-link'),
    doc('A-4', 'patent', 'IN', 'act'),
  ])
  assert.equal(card.docCount, 4)
  assert.equal(card.scope, 'India and International')
  assert.deepEqual(card.documents.map((d) => d.docId), ['A-1', 'A-2', 'A-3', 'A-4'])
  assert.equal(card.documents[2].officialLink, null)
  assert.equal(card.description, 'In our library: 2 Acts, 1 set of Rules and 1 international treaty.')
  assert.equal(scopeOf([doc('B', 'patent', 'INTL', 'treaty')]), 'International')
  assert.equal(describe([doc('C', 'patent', 'IN', 'something new')]), 'In our library: 1 other document.')
})

const channel = (v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)
const luminance = (hex) =>
  [0, 2, 4]
    .map((i) => channel(parseInt(hex.slice(i + 1, i + 3), 16) / 255))
    .reduce((sum, v, i) => sum + v * [0.2126, 0.7152, 0.0722][i], 0)
const contrast = (a, b) => {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x)
  return (hi + 0.05) / (lo + 0.05)
}

test('every accent colour passes WCAG AA for text on white and on the page background, both ways round', () => {
  for (const card of categoryCards(oneEach)) {
    assert.ok(contrast(card.accent, '#ffffff') >= 4.5, `${card.id} on white: ${contrast(card.accent, '#ffffff')}`)
    assert.ok(contrast(card.accent, '#f4e9d4') >= 4.5, `${card.id} on page background`)
  }
})

test('every card has its own illustration: a self-contained square SVG without text or links', () => {
  const files = categoryCards(oneEach).map((c) => c.illustration)
  assert.equal(new Set(files).size, files.length)
  for (const file of files) {
    const url = new URL(`../../public${file}`, import.meta.url)
    assert.ok(existsSync(url), file)
    const svg = readFileSync(url, 'utf-8')
    assert.match(svg, /viewBox="0 0 200 200"/)
    assert.doesNotMatch(svg, /<script|<image|<text|href=|base64/i, file)
  }
})
