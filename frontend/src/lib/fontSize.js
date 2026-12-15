// The A- / A / A+ buttons of the top bar (accessibility). The choice is kept in this browser.
const KEY = 'ipsakti.fontsize'

export const FONT_SIZES = [
  { id: 'small', label: 'A-', name: 'Smaller text', px: 14 },
  { id: 'normal', label: 'A', name: 'Normal text', px: 16 },
  { id: 'large', label: 'A+', name: 'Larger text', px: 19 },
]

export function loadFontSize(storage = globalThis.localStorage) {
  try {
    const saved = storage?.getItem(KEY)
    return FONT_SIZES.some((s) => s.id === saved) ? saved : 'normal'
  } catch {
    return 'normal'
  }
}

export function saveFontSize(id, storage = globalThis.localStorage) {
  try {
    storage?.setItem(KEY, id)
  } catch {
    // storage blocked: the size lasts until the page is closed
  }
}

export const pixelsFor = (id) => (FONT_SIZES.find((s) => s.id === id) ?? FONT_SIZES[1]).px
