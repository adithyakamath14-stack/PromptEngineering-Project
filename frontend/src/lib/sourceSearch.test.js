import assert from 'node:assert/strict'
import { test } from 'node:test'
import { categoryName, matches } from './sourceSearch.js'

const act = { doc_id: 'IP-004', title: 'The Trade Marks Act, 1999', authority: 'Office of CGPDTM', category: 'trademark' }

test('every word must be found, in any order, whatever the case', () => {
  assert.ok(matches(act, ''))
  assert.ok(matches(act, 'trade marks'))
  assert.ok(matches(act, '  ACT   1999 '))
  assert.ok(matches(act, 'ip-004'))
  assert.ok(!matches(act, 'trade patent'))
})

test('the category name is searchable', () => {
  assert.equal(categoryName('trademark'), 'Trade marks')
  assert.ok(matches({ ...act, title: 'Rules' }, 'trade marks'))
  assert.equal(categoryName('unknown_code'), 'unknown_code')
})
