import { Herb, Leaf } from './parts.jsx'

// Reed-like shoots with long narrow leaves above a knobbed rhizome.
const ON_STEM = [
  { x: 82, y: 218, angle: -18, length: 92 },
  { x: 80, y: 190, angle: -160, length: 76 },
  { x: 90, y: 152, angle: -34, length: 88 },
  { x: 92, y: 122, angle: -146, length: 70 },
  { x: 102, y: 88, angle: -52, length: 74 },
  { x: 106, y: 68, angle: -112, length: 56 },
]

export default function HerbGinger() {
  return (
    <Herb name="ginger">
      <path className="h-stem" d="M78 276C78 210 92 130 108 62M104 282C116 248 130 232 142 220" />
      {ON_STEM.map((leaf, i) => (
        <Leaf key={leaf.y} {...leaf} width={17} veins={2} tone={i % 2 ? 'h-leaf-dark' : 'h-leaf'} />
      ))}
      <Leaf x={142} y={220} angle={-46} length={52} width={13} veins={2} />
      <g className="h-root">
        <path d="M36 292c-6-18 14-26 28-18 8-12 30-12 34 2 16-8 36 0 34 14 18-4 30 8 24 18-8 12-30 6-36 0-12 14-34 12-42 0-14 10-34 2-30-6-6 0-12-4-12-10z" />
        <path d="M60 276c-8-14 2-26 12-20s6 18 2 20z" />
      </g>
      <path className="h-ring" d="M56 280q6 12 2 24M96 280q8 12 4 24M130 290q4 8 2 16" />
    </Herb>
  )
}
