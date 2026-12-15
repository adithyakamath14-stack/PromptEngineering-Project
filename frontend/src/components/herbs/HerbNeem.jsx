import { Herb, Leaf } from './parts.jsx'

// points along the twig; each carries a pair of narrow, toothed leaflets
const NODES = [
  [66, 236],
  [88, 192],
  [108, 150],
  [126, 110],
  [142, 76],
]

export default function HerbNeem() {
  return (
    <Herb name="neem">
      <path className="h-stem" d="M30 318C48 272 78 210 108 150S150 62 160 36" />
      {NODES.map(([x, y], i) => (
        <g key={y}>
          <Leaf x={x} y={y} angle={6 - i * 4} length={72 - i * 8} width={20 - i} teeth={7} />
          <Leaf x={x} y={y} angle={-150 + i * 6} length={66 - i * 8} width={19 - i} teeth={7} tone="h-leaf-dark" />
        </g>
      ))}
      <Leaf x={160} y={36} angle={-64} length={40} width={14} teeth={5} />
    </Herb>
  )
}
