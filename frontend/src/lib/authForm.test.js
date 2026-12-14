import assert from 'node:assert/strict'
import { test } from 'node:test'
import { failureMessage, formErrors } from './authForm.js'

const good = { email: ' Asha@example.org ', password: 'long enough', consent: true }

test('a complete form has no errors', () => {
  assert.deepEqual(formErrors(good, true), {})
  assert.deepEqual(formErrors({ ...good, password: 'x', consent: false }, false), {}) // signing in: no password rule
})

test('registration needs an email, 8 to 128 characters and consent', () => {
  assert.deepEqual(Object.keys(formErrors({ email: 'asha', password: 'short', consent: false }, true)).sort(), [
    'consent',
    'email',
    'password',
  ])
  assert.ok(formErrors({ ...good, password: 'x'.repeat(129) }, true).password)
  assert.ok(formErrors({ ...good, password: '' }, false).password)
})

test('server messages are shown only where they are meant for the user', () => {
  assert.equal(failureMessage(401, { message: 'Invalid email or password' }), 'Invalid email or password')
  assert.match(failureMessage(0), /Could not reach/)
  assert.match(failureMessage(500, { message: 'secret detail' }), /could not do that/)
})
