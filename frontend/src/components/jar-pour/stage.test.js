import assert from 'node:assert/strict'
import { test } from 'node:test'
import { SEAL_MS, VESSELS, cx, sealDelay, stageClasses, stageStatus, vesselForPage, whenSealed } from './stage.js'

function fakeTimers() {
  const pending = new Map()
  let next = 0
  return {
    pending,
    setTimeout(fn, ms) {
      pending.set(++next, { fn, ms })
      return next
    },
    clearTimeout: (id) => pending.delete(id),
    run() {
      for (const [id, { fn }] of [...pending]) {
        pending.delete(id)
        fn()
      }
    },
  }
}

test('each tab has its own vessel, so switching tabs changes the vessel', () => {
  assert.equal(vesselForPage('signin'), 'amber-jar')
  assert.equal(vesselForPage('register'), 'clear-jar')
  assert.ok([vesselForPage('signin'), vesselForPage('register')].every((v) => VESSELS.includes(v)))
  assert.equal(cx('a', false, undefined, 'b'), 'a b')
})

test('a failed sign-in sloshes; a successful one seals', () => {
  assert.equal(stageStatus({ failed: false, sealing: false }), 'idle')
  assert.equal(stageStatus({ failed: true, sealing: false }), 'error')
  assert.equal(stageStatus({ failed: true, sealing: true }), 'success')
  assert.match(stageClasses('error', false), /jar-sloshing/)
  assert.doesNotMatch(stageClasses('idle', false), /sloshing|sealed|still/)
  assert.match(stageClasses('success', false), /jar-sealed/)
})

test('onSealed is called after the lid time, only on success, and can be cancelled', () => {
  const timers = fakeTimers()
  let sealed = 0
  const count = () => sealed++
  whenSealed('idle', false, count, timers)
  whenSealed('error', false, count, timers)
  assert.equal(timers.pending.size, 0)
  whenSealed('success', false, count, timers)
  assert.equal(timers.pending.values().next().value.ms, SEAL_MS)
  timers.run()
  assert.equal(sealed, 1)
  whenSealed('success', false, count, timers)() // cancelled at once
  timers.run()
  assert.equal(sealed, 1)
})

test('reduced motion: no slosh, no waiting, the lid is simply closed', () => {
  assert.equal(sealDelay(true), 0)
  assert.match(stageClasses('error', true), /jar-still/)
  assert.doesNotMatch(stageClasses('error', true), /sloshing/)
  assert.equal(stageClasses('success', true), 'jar-stage jar-still jar-sealed')
  const timers = fakeTimers()
  let sealed = false
  whenSealed('success', true, () => (sealed = true), timers)
  timers.run()
  assert.ok(sealed)
})
