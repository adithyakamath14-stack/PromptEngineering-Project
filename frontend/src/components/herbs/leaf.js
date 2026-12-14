// Path of one leaf, used by the herb drawings. It starts at (0,0) and points along +x; the caller rotates it.
const r = (n) => Math.round(n * 10) / 10

/** Closed outline of a leaf `length` long and `width` wide. `teeth` > 0 gives a saw-toothed edge. */
export function leafPath(length, width, teeth = 0) {
  const half = width / 2
  if (!teeth) {
    return (
      `M0 0C${r(length * 0.2)} ${r(-half * 1.25)} ${r(length * 0.65)} ${r(-half * 1.15)} ${r(length)} 0` +
      `C${r(length * 0.65)} ${r(half * 1.15)} ${r(length * 0.2)} ${r(half * 1.25)} 0 0Z`
    )
  }
  const edge = (side) =>
    Array.from({ length: teeth }, (_, i) => {
      const at = (i + 1) / (teeth + 1)
      const reach = Math.sin(Math.PI * at) * half * side
      return `L${r(length * at)} ${r(reach)}L${r(length * (at + 0.04))} ${r(reach * 0.62)}`
    })
  return `M0 0${edge(-1).join('')}L${r(length)} 0${edge(1).reverse().join('')}Z`
}
