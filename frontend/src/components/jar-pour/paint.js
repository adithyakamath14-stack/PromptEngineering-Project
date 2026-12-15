// Writes a scene into the SVG of one vessel. The animation never goes through React state.
import { CX, LIQUID, ROWS, SPOUT_Y, clamp, mixAt, rgba, shade, tAt, wallR, yAt } from './engine.js'
import { colourOf, surfaceColour, surfaceR } from './scene.js'

const r1 = (n) => Math.round(n * 10) / 10

function parts(root) {
  if (!root.jarParts) {
    const one = (name) => root.querySelector(`[data-part="${name}"]`)
    const all = (name) => [...root.querySelectorAll(`[data-part="${name}"]`)]
    root.jarParts = {
      body: one('body'), liquid: one('liquid'), clip: one('clip'), surface: one('surface'), mouth: one('mouth'),
      stream: one('stream'), leaf: one('leaf'), lid: one('lid'),
      stops: all('stop'), drops: all('drop'), swirls: all('swirl'),
    }
  }
  return root.jarParts
}

const set = (node, name, value) => {
  if (node && node.getAttribute(name) !== String(value)) node.setAttribute(name, value)
}

/** Outline of the liquid in a vessel one can see into, and the line of its surface. */
function liquidShape(scene) {
  const { profile, liquid, wave } = scene
  if (liquid.level < 0.05) return { body: '', top: '' }
  const surfaceY = yAt(profile, liquid.level / ROWS)
  const scale = Math.min(1, liquid.level / 4) // no tall waves in a puddle
  const last = wave.h.length - 1
  const leftY = surfaceY + wave.h[0] * scale
  const rightY = surfaceY + wave.h[last] * scale
  const wall = (y, sign, i, steps = 12) => {
    const at = yAt(profile, 0) + ((y - profile.floor) * i) / steps
    return `${r1(CX + sign * wallR(profile, tAt(profile, at)))} ${r1(at)}`
  }
  const left = r1(CX - wallR(profile, tAt(profile, leftY)))
  const right = r1(CX + wallR(profile, tAt(profile, rightY)))
  const top = Array.from({ length: wave.h.length }, (_, i) => {
    return `${r1(left + ((right - left) * i) / last)} ${r1(surfaceY + wave.h[i] * scale)}`
  }).join('L')
  const up = Array.from({ length: 13 }, (_, i) => wall(leftY, -1, i)).join('L')
  const down = Array.from({ length: 13 }, (_, i) => wall(rightY, 1, 12 - i)).join('L')
  return { body: `M${up}L${top}L${down}Z`, top: `M${top}` }
}

/** The line of ripples across a mouth. */
function mouthRipple(scene) {
  const { wave } = scene
  const half = surfaceR(scene) * 0.86
  const y = scene.profile.mouthY
  const last = wave.h.length - 1
  return `M${wave.h.map((h, i) => `${r1(CX - half + (2 * half * i) / last)} ${r1(y + h * 0.3)}`).join('L')}`
}

function paintLiquid(p, scene) {
  const { liquid, profile } = scene
  const colour = surfaceColour(scene)
  if (profile.mouthY) {
    set(p.mouth, 'fill', rgba(colour))
    set(p.mouth, 'opacity', r1(clamp((liquid.level - 2) / 6, 0, 1)))
    set(p.surface, 'd', liquid.level > 4 ? mouthRipple(scene) : '')
    return
  }
  const shape = liquidShape(scene)
  set(p.liquid, 'd', shape.body)
  set(p.clip, 'd', shape.body)
  set(p.surface, 'd', shape.top)
  const topRow = Math.max(0, Math.ceil(liquid.level - 1e-9) - 1)
  p.stops.forEach((stop, row) => {
    const at = Math.min(row, topRow)
    set(stop, 'stop-color', rgba(shade(mixAt(liquid, at), 1 - at / Math.max(1, topRow))))
  })
}

function paintStream(p, scene) {
  const { stream } = scene
  if (!stream) return set(p.stream, 'd', '')
  const from = Math.max(SPOUT_Y, stream.tail)
  const points = Array.from({ length: 9 }, (_, i) => {
    const y = from + ((stream.head - from) * i) / 8
    return `${r1(CX + Math.sin(y * 0.06 - stream.headV * 0.02) * 0.9)} ${r1(y)}`
  })
  set(p.stream, 'd', stream.head > from ? `M${points.join('L')}` : '')
  set(p.stream, 'stroke', rgba(colourOf(stream.type)))
  set(p.stream, 'stroke-width', LIQUID[stream.type].width)
}

function paintLeaf(p, scene) {
  const { leaf, wave, profile, liquid } = scene
  set(p.leaf, 'opacity', leaf.shown ? 1 : 0)
  if (!leaf.shown) return
  const half = surfaceR(scene)
  const offset = Math.min(18, half * 0.35)
  const i = Math.round(clamp(offset / (2 * half) + 0.5, 0.05, 0.95) * (wave.h.length - 1))
  const base = profile.mouthY ?? yAt(profile, liquid.level / ROWS)
  const ride = profile.mouthY ? 0.3 : 1
  const slope = (Math.atan2((wave.h[i + 1] - wave.h[i - 1]) * ride, (4 * half) / (wave.h.length - 1)) * 180) / Math.PI
  set(p.leaf, 'transform', `translate(${r1(CX + offset)} ${r1(base + wave.h[i] * ride + leaf.lift.x)}) rotate(${r1(slope + leaf.lift.x * 0.4)})`)
}

export function paint(root, scene) {
  const p = parts(root)
  const { cup, profile } = scene
  set(p.body, 'transform', `translate(${r1(cup.x.x)} ${r1(cup.y)}) rotate(${r1(cup.angle.x)} ${CX} ${profile.floor})`)
  paintLiquid(p, scene)
  paintStream(p, scene)
  p.drops.forEach((node, i) => {
    const d = scene.drops[i]
    set(node, 'r', d ? r1(d.r) : 0)
    if (!d) return
    set(node, 'cx', r1(d.x))
    set(node, 'cy', r1(d.y))
    set(node, 'fill', rgba(d.colour))
  })
  p.swirls.forEach((node, i) => {
    const s = scene.swirls[i]
    set(node, 'opacity', s ? r1(s.life * 0.7) : 0)
    if (!s) return
    set(node, 'rx', r1(4 + (1 - s.life) * 12))
    set(node, 'fill', rgba(s.colour))
    set(node, 'transform', `translate(${r1(s.x)} ${r1(s.y)}) rotate(${r1(s.turn)})`)
  })
  paintLeaf(p, scene)
  set(p.lid, 'transform', `translate(0 ${r1(scene.lid.x)})`)
}
