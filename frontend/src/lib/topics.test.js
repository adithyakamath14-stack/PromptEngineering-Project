import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import { CATEGORIES } from './labels.js'
import { PAGES } from './route.js'
import { MORE_TOPICS, TOPICS, destination, examplesFor } from './topics.js'

const evalFile = new URL('../../../data/eval/test_questions.json', import.meta.url)
const evalQuestions = JSON.parse(readFileSync(evalFile, 'utf-8'))
const all = [...TOPICS, ...MORE_TOPICS]

test('every topic leads to a real page or a category the API accepts', () => {
  const codes = CATEGORIES.map((c) => c.value).filter(Boolean)
  for (const t of all) {
    if (t.page) assert.ok(PAGES.includes(t.page), t.id)
    else assert.ok(codes.includes(t.category), t.id)
  }
  assert.equal(new Set(all.map((t) => t.id)).size, all.length, 'ids are unique')
})

test('every category of the collection has a topic', () => {
  const covered = new Set(all.map((t) => t.category).filter(Boolean))
  for (const c of CATEGORIES.map((x) => x.value).filter(Boolean)) assert.ok(covered.has(c), c)
})

test('example questions are evaluation questions that were answered with citations', () => {
  const answerable = new Map(evalQuestions.filter((q) => q.answerable).map((q) => [q.question, q.qid]))
  for (const t of all) {
    for (const question of t.examples ?? []) assert.ok(answerable.has(question), `${t.id}: ${question}`)
  }
})

test('the patent deadline question whose answer used a superseded rule is not offered', () => {
  const q22 = evalQuestions.find((q) => q.qid === 'Q22').question
  for (const t of all) assert.ok(!(t.examples ?? []).includes(q22))
})

test('destinations', () => {
  assert.deepEqual(destination({ page: 'classify' }), { page: 'classify', params: {} })
  assert.deepEqual(destination({ category: 'patent' }), { page: 'ask', params: { category: 'patent' } })
  assert.equal(examplesFor('trademark').length, 2)
  assert.deepEqual(examplesFor('plant_variety'), [])
})
