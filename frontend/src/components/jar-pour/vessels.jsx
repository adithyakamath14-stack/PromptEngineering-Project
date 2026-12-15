// Hand-drawn vessels (viewBox 320 x 300). Bodies are drawn from the same wall curve the physics uses, so the
// liquid fits. Parts marked data-part are moved by paint.js.
import { CX, PROFILES, ROWS, silhouette, tAt, wallR } from './engine.js'

export function Defs() {
  const across = (id, stops) => (
    <linearGradient id={id} x1="0" y1="0" x2="1" y2="0">
      {stops.map(([offset, colour, opacity = 1]) => (
        <stop key={offset} offset={offset} stopColor={colour} stopOpacity={opacity} />
      ))}
    </linearGradient>
  )
  return (
    <defs>
      {across('jar-glass', [['0', '#8a4a06', 0.46], ['0.18', '#e9a53c', 0.16], ['0.62', '#c97f1a', 0.1], ['1', '#6d3803', 0.5]])}
      {across('jar-glass-clear', [['0', '#4f7a5a', 0.34], ['0.18', '#e4f3df', 0.14], ['0.62', '#a8cfa4', 0.08], ['1', '#3c6247', 0.4]])}
      {across('jar-wood', [['0', '#8a5a2e'], ['0.35', '#c89558'], ['1', '#7a4a22']])}
      {across('jar-clay', [['0', '#8f4526'], ['0.32', '#cf7a50'], ['0.7', '#b5623a'], ['1', '#7a371d']])}
      {across('jar-brass', [['0', '#8c6414'], ['0.3', '#f1d277'], ['0.62', '#c99a2c'], ['1', '#7a560f']])}
      <radialGradient id="jar-pool">
        <stop offset="0" stopColor="#fffaf0" stopOpacity="0.95" />
        <stop offset="1" stopColor="#fffaf0" stopOpacity="0" />
      </radialGradient>
      <radialGradient id="jar-halo">
        <stop offset="0.35" stopColor="#ffd35c" stopOpacity="0.75" />
        <stop offset="1" stopColor="#ffd35c" stopOpacity="0" />
      </radialGradient>
    </defs>
  )
}

const times = (n, make) => Array.from({ length: n }, (_, i) => make(i))

// the liquid seen through glass: one shape filled with a gradient of the slices, plus the swirls of a pour
function Liquid({ id, profile }) {
  return (
    <>
      <defs>
        <linearGradient id={`${id}-fill`} gradientUnits="userSpaceOnUse" x1="0" y1={profile.floor} x2="0" y2={profile.top}>
          {times(ROWS, (i) => (
            <stop key={i} data-part="stop" offset={(i + 0.5) / ROWS} stopColor="transparent" />
          ))}
        </linearGradient>
        <clipPath id={`${id}-clip`}>
          <path data-part="clip" />
        </clipPath>
      </defs>
      <path data-part="liquid" fill={`url(#${id}-fill)`} />
      <g clipPath={`url(#${id}-clip)`}>
        {times(14, (i) => (
          <ellipse key={i} data-part="swirl" rx="6" ry="2.6" opacity="0" />
        ))}
      </g>
      <path data-part="surface" className="jar-surface-line" />
    </>
  )
}

function Pour() {
  return (
    <>
      <path data-part="stream" className="jar-stream" />
      {times(28, (i) => (
        <circle key={i} data-part="drop" r="0" />
      ))}
    </>
  )
}

// a tulsi leaf, drawn around (0,0)
function FloatingLeaf() {
  return (
    <g data-part="leaf" opacity="0">
      <path className="jar-leaf-blade" d="M-17 1C-10-9 8-10 18-1C8 7-9 8-17 1Z" />
      <path className="jar-leaf-rib" d="M-15 1C-3-1 8-1 16-1M-4 0l5-5M2 0l5 4" />
    </g>
  )
}

const Lid = ({ children }) => (
  <g data-part="lid" transform="translate(0 -240)">
    {children}
  </g>
)

// A wide-mouth glass jar with a wooden lid and a paper label; `name` picks its shape, `tint` its glass.
function GlassJar({ id, name, tint, edge }) {
  const profile = PROFILES[name]
  const glass = silhouette(profile, 5)
  const rim = profile.topR + 9
  const left = (y) => CX - wallR(profile, tAt(profile, y)) + 8 // just inside the left wall
  const high = profile.floor - (profile.floor - profile.top) * 0.7
  const low = profile.floor - 20
  const lidY = profile.top - 40
  const grain = rim - 9
  return (
    <>
      <path className="jar-glass-back" d={glass} />
      <Pour />
      <Liquid id={id} profile={profile} />
      <FloatingLeaf />
      <path d={glass} fill={`url(#${tint})`} stroke={edge} strokeWidth="2.5" />
      <path className="jar-shine" d={`M${left(high)} ${high}Q${left((high + low) / 2) - 3} ${(high + low) / 2} ${left(low)} ${low}`} />
      <rect x={CX - rim} y={profile.top - 13} width={rim * 2} height="14" rx="5" fill={`url(#${tint})`} stroke={edge} strokeWidth="2.5" />
      <rect className="jar-label" x="118" y="180" width="84" height="40" rx="5" />
      <text className="jar-label-text" x={CX} y="205">
        IP-SAKTI
      </text>
      <Lid>
        <rect x={CX - rim - 3} y={lidY} width={rim * 2 + 6} height="29" rx="8" fill="url(#jar-wood)" stroke="#5f381a" strokeWidth="2" />
        <path
          className="jar-grain"
          d={`M${CX - grain} ${lidY + 8}q${grain / 2}-5 ${grain} 0t${grain - 4}-1M${CX - grain} ${lidY + 19}q${grain / 2} 5 ${grain} 0t${grain - 6} 1`}
        />
      </Lid>
    </>
  )
}

const AmberJar = ({ id }) => <GlassJar id={id} name="amber-jar" tint="jar-glass" edge="#7a4708" />
const ClearJar = ({ id }) => <GlassJar id={id} name="clear-jar" tint="jar-glass-clear" edge="#486b50" />

// where a band of the given height meets the sides of the pot
function band(profile, y, sag) {
  const r = wallR(profile, tAt(profile, y)) + 2
  return `M${CX - r} ${y}Q${CX} ${y + sag} ${CX + r} ${y}`
}

function Kalash() {
  const profile = PROFILES.kalash
  const clay = { fill: 'url(#jar-clay)', stroke: '#6e3018', strokeWidth: 2.5 }
  return (
    <>
      <path d={silhouette(profile, 4)} {...clay} />
      <path d={`M128 ${profile.top + 2}Q134 122 126 111H194Q186 122 192 ${profile.top + 2}Z`} {...clay} />
      <path className="jar-band" d={band(profile, 184, 24)} />
      <path className="jar-band" d={band(profile, 222, 24)} />
      <path className="jar-band-dots" d={band(profile, 206, 24)} />
      <ellipse cx={CX} cy={profile.mouthY} rx="45" ry="11" {...clay} />
      <ellipse className="jar-mouth" cx={CX} cy={profile.mouthY} rx={profile.mouthR + 2} ry="7.5" />
      <ellipse data-part="mouth" cx={CX} cy={profile.mouthY} rx={profile.mouthR} ry="6" opacity="0" />
      <path data-part="surface" className="jar-surface-line" />
      <FloatingLeaf />
      <Pour />
      <Lid>
        <path d="M112 111Q116 85 160 83T208 111Q160 123 112 111Z" {...clay} />
        <circle cx={CX} cy="78" r="10" {...clay} />
      </Lid>
    </>
  )
}

function Katori() {
  const profile = PROFILES.katori
  const brass = { fill: 'url(#jar-brass)', stroke: '#6d4c0c', strokeWidth: 2.5 }
  return (
    <>
      <path d={silhouette(profile, 3)} {...brass} />
      <ellipse cx={CX} cy={profile.mouthY} rx="77" ry="13" {...brass} />
      <ellipse className="jar-mouth" cx={CX} cy={profile.mouthY} rx={profile.mouthR + 1} ry="9.5" />
      <ellipse data-part="mouth" cx={CX} cy={profile.mouthY} rx={profile.mouthR} ry="8.5" opacity="0" />
      <path data-part="surface" className="jar-surface-line" />
      <FloatingLeaf />
      <Pour />
      <Lid>
        <ellipse cx={CX} cy={profile.mouthY - 4} rx="80" ry="13" {...brass} />
        <circle cx={CX} cy={profile.mouthY - 20} r="9" {...brass} />
      </Lid>
    </>
  )
}

const ART = { 'amber-jar': AmberJar, 'clear-jar': ClearJar, kalash: Kalash, katori: Katori }

export function Vessel({ name, id }) {
  const Art = ART[name] ?? AmberJar
  return (
    <g data-part="body">
      <Art id={id} />
    </g>
  )
}
