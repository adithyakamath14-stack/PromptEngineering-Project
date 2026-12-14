import { Herb, Leaf } from './parts.jsx'

// Broad leaves above a finger rhizome.
export default function HerbTurmeric() {
  return (
    <Herb name="turmeric">
      <path className="h-stem" d="M66 286C70 240 78 210 92 180M66 286C86 250 110 232 128 214M66 286C56 240 48 220 40 196" />
      <Leaf x={92} y={180} angle={-70} length={150} width={58} veins={5} />
      <Leaf x={128} y={214} angle={-30} length={86} width={40} veins={4} tone="h-leaf-dark" />
      <Leaf x={40} y={196} angle={-108} length={110} width={42} veins={4} tone="h-leaf-dark" />
      <g className="h-root-gold">
        <path d="M40 288c8-14 34-12 46-4 14 8 40 2 48 14 4 10-8 16-18 11-10-6-24-2-36 1-18 5-48 0-40-22z" />
        <path d="M84 294c10 8 16 22 8 28-9 4-18-8-14-22z" />
        <path d="M48 292c-8 8-24 12-24 22 3 9 18 4 28-8z" />
      </g>
      <path className="h-ring" d="M58 282q3 12-2 22M78 284q4 11 1 23M104 292q4 8 0 16M122 296q3 7 0 13" />
    </Herb>
  )
}
