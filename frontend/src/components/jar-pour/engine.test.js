import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  FILL, LIQUID, PROFILES, ROWS, createLiquid, createWave, deposit, diffuse, kick, shade, share, silhouette, sink,
  stepWave, stir, wallR, waveEnergy,
} from './engine.js'
import {
  ITEMS, createScene, isResting, knockOff, seal, settled, slosh, stepScene, surfaceColour,
} from './scene.js'
import { VESSELS } from './stage.js'

const close = (a, b, message) => assert.ok(Math.abs(a - b) < 1e-6, `${message ?? ''} ${a} != ${b}`)
const same = (a, b) => a.forEach((v, i) => close(v, b[i], `liquid ${i}`))
const FRAME = 1 / 60
function run(scene, seconds, each) {
  for (let i = 0; i < seconds / FRAME; i++) {
    stepScene(scene, FRAME)
    each?.(scene)
  }
  return scene
}

test('wallR: the wall starts at the floor width and ends at the top width, also outside 0..1', () => {
  for (const profile of Object.values(PROFILES)) {
    close(wallR(profile, 0), profile.baseR)
    close(wallR(profile, 1), profile.topR)
    close(wallR(profile, -3), profile.baseR)
    close(wallR(profile, 9), profile.topR)
    assert.match(silhouette(profile), /^M[\d. ]+Q.*Z$/)
    assert.doesNotMatch(silhouette(profile), /NaN/)
  }
})

test('deposit never exceeds the cap, and counts what went in', () => {
  const liquid = createLiquid()
  close(deposit(liquid, 'kadha', 10.5), 10.5)
  close(deposit(liquid, 'honey', 1000), FILL - 10.5)
  close(deposit(liquid, 'infusion', 3), 0)
  close(deposit(liquid, 'infusion', -3), 0)
  close(liquid.level, FILL)
  same(share(liquid), [10.5, 0, FILL - 10.5])
  for (let row = 0; row < ROWS; row++) {
    assert.ok(liquid.cells[row * 3] + liquid.cells[row * 3 + 1] + liquid.cells[row * 3 + 2] <= 1 + 1e-9)
  }
})

test('stir, diffuse and sink move liquid about without making or losing any', () => {
  const liquid = createLiquid()
  deposit(liquid, 'infusion', 12.3)
  deposit(liquid, 'kadha', 9)
  deposit(liquid, 'honey', 5.4)
  const before = share(liquid)
  for (let i = 0; i < 200; i++) {
    stir(liquid, 0.4)
    diffuse(liquid, 0.1)
    sink(liquid)
  }
  same(share(liquid), before)
  close(liquid.level, 26.7)
})

test('honey poured on top sinks to the bottom', () => {
  const liquid = createLiquid()
  deposit(liquid, 'infusion', 10)
  deposit(liquid, 'honey', 5)
  for (let i = 0; i < 300 && sink(liquid); i++);
  assert.ok(liquid.cells[2] > 0.9, 'the bottom slice is not honey')
})

test('shade always returns a valid colour', () => {
  const mixes = [[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1], [0.2, 0.5, 0.3], [40, 0, 2]]
  for (const mix of mixes) {
    for (const depth of [-1, 0, 0.5, 1, 7]) {
      const { r, g, b, a } = shade(mix, depth)
      assert.ok([r, g, b].every((v) => Number.isInteger(v) && v >= 0 && v <= 255), `${mix}`)
      assert.ok(a >= 0 && a <= 1, `${mix}`)
    }
  }
  assert.equal(shade([0, 0, 0]).a, 0)
})

test('a push makes waves that keep the volume and die down', () => {
  const wave = createWave()
  kick(wave, 100)
  for (let i = 0; i < 12; i++) stepWave(wave, FRAME)
  assert.ok(waveEnergy(wave) > 0.5)
  close(wave.h.reduce((a, b) => a + b, 0), 0)
  for (let i = 0; i < 600; i++) stepWave(wave, FRAME)
  assert.ok(waveEnergy(wave) < 0.1, `${waveEnergy(wave)}`)
})

test('honey pours slower, thinner and with less splash than the others', () => {
  for (const other of ['kadha', 'infusion']) {
    assert.ok(LIQUID.honey.rate < LIQUID[other].rate)
    assert.ok(LIQUID.honey.width < LIQUID[other].width)
    assert.ok(LIQUID.honey.splash < LIQUID[other].splash)
  }
})

test('every vessel fills to its recipe, drops its leaf and then comes to rest', () => {
  for (const vessel of VESSELS) {
    const scene = createScene(vessel)
    let poured = false
    run(scene, 14, (s) => (poured ||= Boolean(s.stream)))
    const wanted = ITEMS[vessel].layers.reduce((sum, l) => sum + l.amount, 0)
    assert.ok(poured, `${vessel}: never poured`)
    close(scene.liquid.level, wanted, vessel)
    assert.ok(wanted <= FILL, vessel)
    assert.equal(scene.leaf.shown, ITEMS[vessel].topping === 'leaf', vessel)
    assert.ok(isResting(scene), `${vessel}: still moving after 14 s`)
    assert.ok(surfaceColour(scene).a > 0)
  }
})

test('a new vessel springs in before anything is poured', () => {
  const scene = createScene('kalash', { enter: true })
  stepScene(scene, FRAME)
  assert.ok(scene.cup.x.x > 200 && !scene.landed && !scene.stream)
  run(scene, 2)
  assert.ok(scene.landed && scene.liquid.level > 0)
})

test('slosh disturbs a resting vessel, which then settles again', () => {
  const scene = run(createScene('amber-jar'), 14)
  slosh(scene)
  assert.ok(!isResting(run(scene, 0.2)))
  assert.ok(Math.abs(scene.cup.x.x) > 1 && waveEnergy(scene.wave) > 0.5)
  assert.ok(isResting(run(scene, 8)))
})

test('success at any moment: the lid closes on a full vessel, with no stream left', () => {
  for (const after of [0, 0.1, 1, 3, 14]) {
    for (const vessel of VESSELS) {
      const scene = run(createScene(vessel, { enter: after < 1 }), after)
      seal(scene)
      run(scene, 0.9) // the time the page waits before moving on
      close(scene.liquid.level, ITEMS[vessel].layers.reduce((sum, l) => sum + l.amount, 0), `${vessel} after ${after}`)
      assert.ok(!scene.stream && !scene.queue.length && Math.abs(scene.lid.x) < 12, `${vessel} after ${after}`)
      assert.ok(isResting(run(scene, 6)), `${vessel} after ${after}: still moving`)
    }
  }
})

test('a knocked vessel leaves the picture', () => {
  const knocked = run(createScene('kalash'), 1)
  knockOff(knocked)
  assert.ok(!isResting(knocked))
  assert.ok(isResting(run(knocked, 2)))
})

test('reduced motion gets the end state at once: full, layered, leaf on top', () => {
  const scene = settled('amber-jar')
  close(scene.liquid.level, 34)
  assert.ok(scene.leaf.shown && !scene.stream && isResting(scene))
  assert.ok(scene.liquid.cells[2] > 0.99, 'honey at the bottom')
})
