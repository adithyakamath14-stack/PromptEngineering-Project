import { leafPath } from './leaf.js'

// A leaf with its midrib and side veins, pointing in direction `angle` (degrees, 0 = right, -90 = up).
export function Leaf({ x, y, angle, length, width, tone = 'h-leaf', teeth = 0, veins = 3 }) {
  return (
    <g transform={`translate(${x} ${y}) rotate(${angle})`}>
      <path className={tone} d={leafPath(length, width, teeth)} />
      <path className="h-rib" d={`M${length * 0.04} 0Q${length * 0.5} ${-width * 0.06} ${length * 0.92} 0`} />
      {Array.from({ length: veins }, (_, i) => {
        const at = length * (0.22 + (0.55 * i) / Math.max(1, veins - 1))
        return (
          <path
            key={i}
            className="h-rib"
            d={`M${at} 0l${length * 0.12} ${-width * 0.26}M${at} 0l${length * 0.12} ${width * 0.26}`}
          />
        )
      })}
    </g>
  )
}

// Every herb: 200 x 320, rooted near the bottom left and leaning towards the content on its right.
export function Herb({ name, children }) {
  return (
    <svg className={`herb-art herb-${name}`} viewBox="0 0 200 320" focusable="false" aria-hidden="true">
      {children}
    </svg>
  )
}
