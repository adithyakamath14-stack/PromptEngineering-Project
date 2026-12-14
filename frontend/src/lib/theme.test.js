import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'

const css = readFileSync(new URL('../styles/theme.css', import.meta.url), 'utf-8')
const tokens = Object.fromEntries([...css.matchAll(/--([\w-]+):\s*([^;]+);/g)].map((m) => [m[1], m[2].trim()]))

/** Follows var(--x) references down to a #rrggbb value. */
function hex(name) {
  let value = tokens[name]
  while (value?.startsWith('var(')) value = tokens[value.slice(6, -1)]
  assert.match(value ?? '', /^#[0-9a-f]{6}$/i, `--${name} is not a colour`)
  return value
}

const channel = (v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)
const luminance = (colour) =>
  [0.2126, 0.7152, 0.0722].reduce((sum, weight, i) => {
    return sum + weight * channel(parseInt(colour.slice(1 + i * 2, 3 + i * 2), 16) / 255)
  }, 0)
function contrast(a, b) {
  const [hi, lo] = [luminance(hex(a)), luminance(hex(b))].sort((x, y) => y - x)
  return (hi + 0.05) / (lo + 0.05)
}

const LIGHT = ['bg', 'surface', 'panel-raised']
// text colour -> backgrounds it is used on
const TEXT = {
  text: [...LIGHT, 'accent-soft', 'warn-bg', 'error-bg'],
  muted: [...LIGHT, 'accent-soft', 'warn-bg'],
  accent: [...LIGHT, 'accent-soft', 'warn-bg'],
  'clay-dark': LIGHT,
  intl: LIGHT,
  medium: LIGHT,
  error: [...LIGHT, 'error-bg'],
  'on-accent': ['accent', 'error', 'intl'],
}

test('every text colour passes WCAG AA (4.5:1) on every background it is used on', () => {
  for (const [colour, backgrounds] of Object.entries(TEXT)) {
    for (const background of backgrounds) {
      const ratio = contrast(colour, background)
      assert.ok(ratio >= 4.5, `--${colour} on --${background}: ${ratio.toFixed(2)}`)
    }
  }
})

test('input edges and the focus ring stand out (3:1) from what surrounds them', () => {
  for (const background of LIGHT) {
    assert.ok(contrast('line-strong', background) >= 3, `line-strong on ${background}`)
    assert.ok(contrast('accent', background) >= 3, `focus ring on ${background}`)
  }
  assert.ok(contrast('gold', 'accent') >= 3, 'focus ring inside the menu bar')
})
