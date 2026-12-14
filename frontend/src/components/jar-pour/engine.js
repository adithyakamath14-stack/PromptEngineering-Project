// Pure physics and geometry of the jar stage (no React, no DOM). Units are those of the 320 x 300 picture.
export const CX = 160
export const ROWS = 40 // the vessel's height is cut into this many horizontal slices of liquid
export const FILL = 34 // a vessel is never filled above this many slices
export const SPOUT_Y = -8
export const GRAVITY = 900

export const TYPES = ['kadha', 'infusion', 'honey']
export const TYPE_INDEX = { kadha: 0, infusion: 1, honey: 2 }

// rate: slices a second; width: of the stream; splash and swirl: how much it disturbs what is there
export const LIQUID = {
  kadha: { rate: 18, width: 5.5, splash: 1, swirl: 1, density: 1.05, rgb: [76, 43, 18], alpha: 0.95 },
  infusion: { rate: 18, width: 6, splash: 1.2, swirl: 0.8, density: 1, rgb: [180, 204, 122], alpha: 0.8 },
  honey: { rate: 8, width: 3.5, splash: 0.2, swirl: 0.3, density: 1.4, rgb: [229, 160, 24], alpha: 0.96 },
}

// One quadratic wall per vessel: half-width at the floor, at the control point and at the top of the body.
// `mouthY` is set for vessels one cannot see into: the pour is then shown at the mouth.
export const PROFILES = {
  'amber-jar': { top: 104, floor: 256, baseR: 62, ctrlR: 90, topR: 56 },
  'clear-jar': { top: 84, floor: 256, baseR: 54, ctrlR: 64, topR: 46 }, // taller and straighter
  kalash: { top: 134, floor: 258, baseR: 42, ctrlR: 120, topR: 28, mouthY: 111, mouthR: 34 },
  katori: { top: 198, floor: 258, baseR: 34, ctrlR: 82, topR: 74, mouthY: 198, mouthR: 68 },
}

export const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v))
const r1 = (n) => Math.round(n * 10) / 10

/** Half-width of the vessel at height t (0 = floor, 1 = top of the body). */
export function wallR(profile, t) {
  const u = clamp(t, 0, 1)
  return (1 - u) ** 2 * profile.baseR + 2 * (1 - u) * u * profile.ctrlR + u * u * profile.topR
}

export const yAt = (profile, t) => profile.floor - t * (profile.floor - profile.top)
export const tAt = (profile, y) => (profile.floor - y) / (profile.floor - profile.top)

/** Closed outline of the body, `pad` outside the wall. */
export function silhouette(profile, pad = 0, steps = 24) {
  const side = (sign) =>
    Array.from({ length: steps + 1 }, (_, i) => {
      const t = i / steps
      return `${r1(CX + sign * (wallR(profile, t) + pad))} ${r1(yAt(profile, t))}`
    })
  const floor = r1(profile.floor + pad)
  const right = side(1).reverse()
  return `M${r1(CX - profile.baseR - pad + 10)} ${floor}Q${side(-1)[0].split(' ')[0]} ${floor} ${side(-1).join('L')}L${right.join('L')}Q${r1(CX + profile.baseR + pad)} ${floor} ${r1(CX + profile.baseR + pad - 10)} ${floor}Z`
}

// ---- the liquid: ROWS slices, each holding some of the three liquids (a full slice sums to 1) -----------------

export const createLiquid = () => ({ cells: new Float64Array(ROWS * 3), level: 0 })

const fillOf = (cells, i) => cells[i * 3] + cells[i * 3 + 1] + cells[i * 3 + 2]
const topRow = (liquid) => Math.ceil(liquid.level - 1e-9) - 1

/** Pours `amount` slices of `type` on top, never above `cap`. Returns how much went in. */
export function deposit(liquid, type, amount, cap = FILL) {
  const added = Math.max(0, Math.min(amount, Math.min(cap, ROWS) - liquid.level))
  let left = added
  while (left > 1e-9) {
    const row = Math.min(ROWS - 1, Math.floor(liquid.level + 1e-9))
    const put = Math.min(row + 1 - liquid.level, left)
    liquid.cells[row * 3 + TYPE_INDEX[type]] += put
    liquid.level += put
    left -= put
  }
  return added
}

// Swaps equal volumes between two slices, so that neither their fill nor the total of any liquid changes.
function exchange(cells, i, j, fraction) {
  const a = fillOf(cells, i)
  const b = fillOf(cells, j)
  const volume = fraction * Math.min(a, b)
  if (volume <= 0) return
  for (let c = 0; c < 3; c++) {
    const out = (cells[i * 3 + c] / a) * volume
    const back = (cells[j * 3 + c] / b) * volume
    cells[i * 3 + c] += back - out
    cells[j * 3 + c] += out - back
  }
}

/** Mixes the upper `depth` slices, strongest at the surface: what a falling stream does. */
export function stir(liquid, strength, depth = 12) {
  const top = topRow(liquid)
  for (let i = top; i > Math.max(0, top - depth); i--) {
    exchange(liquid.cells, i, i - 1, clamp(strength, 0, 0.5) * (1 - (top - i) / depth))
  }
}

/** Slow blending of every pair of neighbouring slices. */
export function diffuse(liquid, rate) {
  for (let i = 0; i < topRow(liquid); i++) exchange(liquid.cells, i, i + 1, clamp(rate, 0, 0.5))
}

// pairs [heavier, lighter] by channel index
const HEAVIER = TYPES.flatMap((a, i) => TYPES.flatMap((b, j) => (LIQUID[a].density > LIQUID[b].density ? [[i, j]] : [])))

/**
 * Settling: between each slice and the one below, heavier liquid above trades places with lighter liquid below,
 * so the layers separate again with honey at the bottom. True if anything moved.
 */
export function sink(liquid, fraction = 0.5) {
  const { cells } = liquid
  let moved = false
  for (let row = 1; row <= topRow(liquid); row++) {
    for (const [heavy, light] of HEAVIER) {
      const upper = row * 3
      const lower = (row - 1) * 3
      const volume = fraction * Math.min(cells[upper + heavy], cells[lower + light])
      if (volume <= 1e-5) continue
      cells[upper + heavy] -= volume
      cells[lower + heavy] += volume
      cells[lower + light] -= volume
      cells[upper + light] += volume
      moved = true
    }
  }
  return moved
}

/** Total of each liquid in the vessel, in slices: [kadha, infusion, honey]. */
export function share(liquid) {
  const total = [0, 0, 0]
  for (let i = 0; i < ROWS * 3; i++) total[i % 3] += liquid.cells[i]
  return total
}

export const mixAt = (liquid, row) => [0, 1, 2].map((c) => liquid.cells[row * 3 + c])

/** Colour of a mix, darker towards the floor (`depth` 0..1). An empty mix is transparent. */
export function shade(mix, depth = 0) {
  const total = mix[0] + mix[1] + mix[2]
  if (!(total > 1e-9)) return { r: 0, g: 0, b: 0, a: 0 }
  const blend = (pick) => TYPES.reduce((sum, type, c) => sum + (mix[c] / total) * pick(LIQUID[type]), 0)
  const dim = 1 - 0.18 * clamp(depth, 0, 1)
  const channel = (c) => clamp(Math.round(blend((l) => l.rgb[c]) * dim), 0, 255)
  return { r: channel(0), g: channel(1), b: channel(2), a: clamp(blend((l) => l.alpha), 0, 1) }
}

export const rgba = ({ r, g, b, a }) => `rgba(${r},${g},${b},${Math.round(a * 100) / 100})`

// ---- the surface: damped waves ------------------------------------------------------------------------------

export const createWave = (n = 25) => ({ h: new Float64Array(n), v: new Float64Array(n) })

/** A sideways push: one side starts up, the other down (slosh). */
export function kick(wave, strength) {
  const last = wave.h.length - 1
  for (let i = 0; i <= last; i++) wave.v[i] += strength * ((2 * i) / last - 1)
}

/** Something lands at `at` (0 = left, 1 = right) and pushes the surface down there. */
export function poke(wave, at, strength) {
  const last = wave.h.length - 1
  for (let i = 0; i <= last; i++) wave.v[i] += strength * Math.exp(-(((i / last - at) * 7) ** 2))
}

export function stepWave(wave, dt, damping = 2.6) {
  const { h, v } = wave
  const last = h.length - 1
  for (let i = 0; i <= last; i++) {
    const neighbours = (h[i - 1] ?? h[i]) + (h[i + 1] ?? h[i]) - 2 * h[i]
    v[i] += (neighbours * 700 - h[i] * 30 - v[i] * damping) * dt
  }
  let mean = 0
  for (let i = 0; i <= last; i++) {
    h[i] = clamp(h[i] + v[i] * dt, -13, 13)
    mean += h[i]
  }
  mean /= h.length
  for (let i = 0; i <= last; i++) h[i] -= mean // what goes down on one side comes up on another
}

export const waveEnergy = (wave) => wave.h.reduce((sum, h, i) => sum + Math.abs(h) + Math.abs(wave.v[i]) / 20, 0) / wave.h.length

// ---- the vessel ----------------------------------------------------------------------------------------------

export function stepSpring(spring, target, stiffness, damping, dt) {
  spring.v += ((target - spring.x) * stiffness - spring.v * damping) * dt
  spring.x += spring.v * dt
}

/** A cup at rest at 0, springing in from the side, or knocked away (`knocked` holds its velocities). */
export function stepCup(cup, dt) {
  if (cup.knocked) {
    cup.knocked.vy += GRAVITY * dt
    cup.x.x += cup.knocked.vx * dt
    cup.y += cup.knocked.vy * dt
    cup.angle.x += cup.knocked.va * dt
    return
  }
  stepSpring(cup.x, 0, 130, 15, dt)
  stepSpring(cup.angle, 0, 160, 9, dt)
}
