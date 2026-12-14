import { Herb, Leaf } from './parts.jsx'

const PAIRS = [
  { x: 74, y: 240, size: 62 },
  { x: 92, y: 182, size: 56 },
  { x: 112, y: 128, size: 46 },
  { x: 128, y: 86, size: 34 },
]

export default function HerbTulsi() {
  return (
    <Herb name="tulsi">
      <path className="h-stem" d="M56 318C66 250 96 190 112 128S134 66 142 40" />
      {PAIRS.map(({ x, y, size }) => (
        <g key={y}>
          <Leaf x={x} y={y} angle={-14} length={size} width={size * 0.56} teeth={6} />
          <Leaf x={x} y={y} angle={-158} length={size * 0.9} width={size * 0.52} teeth={6} tone="h-leaf-dark" />
        </g>
      ))}
      {/* the flower spike */}
      {[0, 1, 2, 3, 4].map((i) => (
        <g key={i}>
          <circle className="h-bloom" cx={141 - i * 1.5 - 6} cy={42 + i * 8} r={3.6} />
          <circle className="h-bloom" cx={143 - i * 1.5 + 6} cy={46 + i * 8} r={3.2} />
        </g>
      ))}
    </Herb>
  )
}
