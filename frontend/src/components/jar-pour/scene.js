// The simulation of one vessel from the moment it arrives: pour, ripples, drips, swirls, floating leaf, lid.
// Pure: it only changes the scene object, so node can run it.
import {
  CX, FILL, GRAVITY, LIQUID, PROFILES, ROWS, SPOUT_Y, TYPES, clamp, createLiquid, createWave, deposit, diffuse,
  kick, mixAt, poke, shade, sink, stepCup, stepSpring, stepWave, stir, wallR, waveEnergy, yAt,
} from './engine.js'

/** What each vessel is filled with, in the order poured (amounts in slices; together at most FILL). */
export const ITEMS = {
  'amber-jar': {
    id: 'amber-jar',
    name: 'Amber jar',
    vessel: 'amber-jar',
    layers: [{ type: 'kadha', amount: 13 }, { type: 'infusion', amount: 13 }, { type: 'honey', amount: 8 }],
    topping: 'leaf',
  },
  'clear-jar': {
    id: 'clear-jar',
    name: 'Clear jar',
    vessel: 'clear-jar',
    layers: [{ type: 'kadha', amount: 9 }, { type: 'infusion', amount: 15 }, { type: 'honey', amount: 10 }],
    topping: 'leaf',
  },
  kalash: {
    id: 'kalash',
    name: 'Kalash',
    vessel: 'kalash',
    layers: [{ type: 'infusion', amount: 18 }, { type: 'kadha', amount: 10 }, { type: 'honey', amount: 6 }],
    topping: 'leaf',
  },
  katori: { id: 'katori', name: 'Katori', vessel: 'katori', layers: [{ type: 'honey', amount: 12 }], topping: 'none' },
}

const LID_UP = -240
const RUSH = 90 // slices a second: what is still to pour once the attempt has succeeded
const SETTLE_S = 3 // layers keep settling for this long after the last drop

// small repeatable random numbers, so a run can be reproduced
const random = (seed) => () => (seed = (seed * 16807) % 2147483647) / 2147483647

export function createScene(vessel, { enter = false, seed = 7 } = {}) {
  const item = ITEMS[vessel] ?? ITEMS['amber-jar']
  return {
    item,
    profile: PROFILES[item.vessel],
    liquid: createLiquid(),
    wave: createWave(),
    cup: { x: { x: enter ? 300 : 0, v: 0 }, y: 0, angle: { x: enter ? 7 : 0, v: 0 }, knocked: null },
    queue: item.layers.map((layer) => ({ ...layer })),
    stream: null,
    drops: [],
    swirls: [],
    leaf: { shown: false, lift: { x: -70, v: 0 } },
    lid: { x: LID_UP, v: 0 },
    sealed: false,
    landed: !enter,
    wait: 0.25, // before the pour starts
    quiet: 0, // seconds since liquid last arrived
    clock: 0,
    random: random(seed),
  }
}

/** Height at which something falling onto the vessel arrives. */
export function landingY(scene) {
  const { profile, liquid } = scene
  return profile.mouthY ?? yAt(profile, liquid.level / ROWS)
}

/** Half-width of the surface that can be seen. */
export function surfaceR(scene) {
  const { profile, liquid } = scene
  return profile.mouthR ?? Math.max(6, wallR(profile, liquid.level / ROWS) - 1)
}

function drop(scene, props) {
  if (scene.drops.length < 28) scene.drops.push({ r: 2, vx: 0, vy: 0, ...props })
}

export const colourOf = (type) => shade([0, 1, 2].map((c) => Number(TYPES[c] === type)))

function arrive(scene, type, amount, dt) {
  const { liquid, random: rnd } = scene
  const properties = LIQUID[type]
  deposit(liquid, type, amount)
  scene.quiet = 0
  stir(liquid, properties.swirl * dt * 2, 4 + Math.round(properties.swirl * 6))
  poke(scene.wave, 0.5, properties.splash * 260 * dt)
  const y = landingY(scene)
  if (rnd() < properties.splash * dt * 22) {
    drop(scene, { x: CX + (rnd() - 0.5) * 8, y: y - 2, vx: (rnd() - 0.5) * 130, vy: -50 - rnd() * 110 * properties.splash,
      r: 1 + rnd() * 1.6, colour: colourOf(type) })
  }
  if (!scene.profile.mouthY && scene.swirls.length < 14 && rnd() < properties.swirl * dt * 14) {
    scene.swirls.push({ x: CX + (rnd() - 0.5) * 10, y: y + 5, vx: (rnd() - 0.5) * 55, vy: 30 + rnd() * 55,
      turn: rnd() * 180, life: 1, colour: colourOf(type) })
  }
}

function stepStream(scene, dt) {
  if (!scene.stream) {
    if (!scene.queue.length) return
    scene.wait -= dt
    if (scene.wait > 0) return
    const { type, amount } = scene.queue.shift()
    scene.stream = { type, left: amount, head: SPOUT_Y, headV: 380, tail: SPOUT_Y, tailV: 380 }
  }
  const stream = scene.stream
  const stop = landingY(scene)
  stream.headV += GRAVITY * dt
  stream.head = Math.min(stop, stream.head + stream.headV * dt)
  if (stream.left > 0) {
    if (stream.head < stop) return
    const amount = Math.min(stream.left, LIQUID[stream.type].rate * dt)
    stream.left = scene.liquid.level >= FILL - 1e-6 ? 0 : stream.left - amount
    arrive(scene, stream.type, amount, dt)
    return
  }
  // the tap is closed: the end of the stream falls, then a last drip follows
  stream.tailV += GRAVITY * dt
  stream.tail += stream.tailV * dt
  if (stream.tail < stop) return
  drop(scene, { x: CX, y: SPOUT_Y, vy: 30, r: LIQUID[stream.type].width / 2, colour: colourOf(stream.type) })
  scene.stream = null
  scene.wait = 0.06
}

function stepParticles(scene, dt) {
  const y = landingY(scene)
  scene.drops = scene.drops.filter((d) => {
    d.vy += GRAVITY * dt
    d.x += d.vx * dt
    d.y += d.vy * dt
    if (d.vy > 0 && d.y >= y) {
      poke(scene.wave, clamp((d.x - CX) / (2 * surfaceR(scene)) + 0.5, 0, 1), 6 + d.r * 5)
      return false
    }
    return d.y < 320
  })
  const floor = scene.profile.floor - 5
  scene.swirls = scene.swirls.filter((s) => {
    s.x += s.vx * dt
    s.y = Math.min(floor, s.y + s.vy * dt)
    s.vx *= 1 - 1.8 * dt
    s.vy *= 1 - 1.4 * dt
    s.turn += s.vx * 4 * dt
    s.life -= dt * 0.75
    return s.life > 0
  })
}

const poured = (scene) => !scene.stream && !scene.queue.length

// Success came before the pour was over: fill the rest quickly, so the lid never closes on a half-empty jar.
function topUp(scene, dt) {
  const next = scene.queue[0]
  if (!next) return
  const amount = Math.min(next.amount, RUSH * dt)
  deposit(scene.liquid, next.type, amount)
  next.amount -= amount
  scene.quiet = 0
  if (next.amount <= 1e-6 || scene.liquid.level >= FILL - 1e-6) scene.queue.shift()
}

export function stepScene(scene, dt) {
  const step = clamp(dt, 0, 1 / 20)
  stepCup(scene.cup, step)
  if (scene.cup.knocked) return
  if (!scene.landed && Math.abs(scene.cup.x.x) < 5) {
    scene.landed = true
    kick(scene.wave, 25)
  }
  if (scene.sealed) topUp(scene, step)
  else if (scene.landed) stepStream(scene, step)
  scene.quiet += step
  stepWave(scene.wave, step)
  stepParticles(scene, step)
  scene.clock += step
  if (scene.clock >= 0.05) {
    scene.clock = 0
    if (scene.quiet < SETTLE_S) {
      sink(scene.liquid)
      diffuse(scene.liquid, 0.001)
    }
  }
  if (!scene.leaf.shown && poured(scene) && !scene.drops.length && scene.item.topping === 'leaf') scene.leaf.shown = true
  if (scene.leaf.shown) stepSpring(scene.leaf.lift, 0, 90, 8, step)
  if (scene.sealed) stepSpring(scene.lid, 0, 120, 14, step)
}

const still = (spring, target) => Math.abs(spring.x - target) < 0.15 && Math.abs(spring.v) < 1

/** True when nothing would visibly move any more, so the animation loop can stop. */
export function isResting(scene) {
  if (scene.cup.knocked) return scene.cup.x.x < -360 || scene.cup.y > 360
  if (!still(scene.cup.x, 0) || !still(scene.cup.angle, 0)) return false
  if (scene.sealed) return poured(scene) && still(scene.lid, 0) && waveEnergy(scene.wave) < 0.2 && !scene.drops.length
  return (
    scene.landed && poured(scene) && !scene.drops.length && !scene.swirls.length && scene.quiet >= SETTLE_S &&
    waveEnergy(scene.wave) < 0.1 && (!scene.leaf.shown || still(scene.leaf.lift, 0))
  )
}

/** A failed attempt: the liquid sloshes and the vessel shakes. */
export function slosh(scene, strength = 1) {
  kick(scene.wave, 120 * strength)
  scene.cup.x.v -= 210 * strength
  scene.cup.angle.v += 55 * strength
}

/** Success: the stream stops, what is left rushes in and the lid comes down (`instant`: it is simply closed). */
export function seal(scene, instant = false) {
  scene.sealed = true
  if (instant) scene.lid = { x: 0, v: 0 }
  if (scene.stream?.left > 0) scene.queue.unshift({ type: scene.stream.type, amount: scene.stream.left })
  scene.stream = null
  scene.drops = []
}

export function knockOff(scene) {
  scene.cup.knocked = { vx: -520, vy: -210, va: -230 }
  scene.stream = null
  scene.queue = []
  scene.drops = []
  scene.swirls = []
}

/** The end state at once, for reduced motion: filled, layered, leaf on top. */
export function settled(vessel) {
  const scene = createScene(vessel)
  const layers = [...scene.item.layers].sort((a, b) => LIQUID[b.type].density - LIQUID[a.type].density)
  layers.forEach((layer) => deposit(scene.liquid, layer.type, layer.amount))
  scene.queue = []
  scene.quiet = SETTLE_S
  scene.leaf = { shown: scene.item.topping === 'leaf', lift: { x: 0, v: 0 } }
  return scene
}

/** Colour of the surface, used where only the surface can be seen. */
export const surfaceColour = (scene) =>
  shade(mixAt(scene.liquid, Math.max(0, Math.ceil(scene.liquid.level - 1e-9) - 1)))
