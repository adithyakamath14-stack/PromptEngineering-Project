// The decorative jar beside the sign-in form: liquids are poured into an Ayurvedic vessel, with waves, drips,
// swirls, settling layers and a floating tulsi leaf. Written for this project from a description of the effect;
// no code of another component is used. engine.js (physics), scene.js (one vessel's story), paint.js (to SVG).
import { useEffect, useId, useLayoutEffect, useRef, useState } from 'react'
import useReducedMotion from '../../lib/useReducedMotion.js'
import { createLoop } from './loop.js'
import { paint } from './paint.js'
import { createScene, knockOff, seal, settled, slosh } from './scene.js'
import { stageClasses, whenSealed } from './stage.js'
import { Defs, Vessel } from './vessels.jsx'
import './jar-pour.css'

// One vessel on the stage. Its physics lives in `scene` and is changed in place, never through React state.
function Actor({ vessel, enter, leaving, status, reducedMotion, loop }) {
  const id = useId()
  const root = useRef(null)
  const [scene] = useState(() => (reducedMotion ? settled(vessel) : createScene(vessel, { enter })))

  useLayoutEffect(() => loop.add(root.current, scene), [loop, scene])

  useEffect(() => {
    if (!leaving) return
    knockOff(scene)
    loop.wake()
  }, [leaving, loop, scene])

  useEffect(() => {
    if (leaving || status === 'idle') return
    if (status === 'error' && !reducedMotion) slosh(scene)
    if (status === 'success') seal(scene, reducedMotion)
    paint(root.current, scene)
    loop.wake()
  }, [status, leaving, reducedMotion, loop, scene])

  return (
    <g ref={root} data-actor={leaving ? 'leaving' : 'current'}>
      <Vessel name={vessel} id={id} />
    </g>
  )
}

/**
 * vessel: 'amber-jar' | 'clear-jar' | 'kalash' | 'katori'; changing it knocks the old one off and springs the new one in.
 * status: 'idle' | 'error' (slosh and shake) | 'success' (lid closes, glow; then onSealed is called).
 */
export default function JarStage({ vessel = 'amber-jar', status = 'idle', onSealed }) {
  const reducedMotion = useReducedMotion()
  const [turn, setTurn] = useState({ vessel, previous: null, count: 0 })
  if (turn.vessel !== vessel) setTurn({ vessel, previous: turn.vessel, count: turn.count + 1 })

  const [loop] = useState(createLoop)

  const sealed = useRef(onSealed)
  useEffect(() => {
    sealed.current = onSealed
  })
  useEffect(() => whenSealed(status, reducedMotion, () => sealed.current?.()), [status, reducedMotion])

  const key = (count) => `${count}-${reducedMotion}`
  return (
    <div className={stageClasses(status, reducedMotion)} aria-hidden="true" data-vessel={vessel} data-status={status}>
      <svg viewBox="0 0 320 300" focusable="false">
        <Defs />
        <ellipse cx="160" cy="262" rx="150" ry="34" fill="url(#jar-pool)" />
        <circle className="jar-glow" cx="160" cy="176" r="140" fill="url(#jar-halo)" />
        <ellipse className="jar-shadow" cx="160" cy="264" rx="84" ry="9" />
        {turn.previous && !reducedMotion && (
          <Actor key={key(turn.count - 1)} vessel={turn.previous} leaving status="idle" loop={loop} />
        )}
        <Actor
          key={key(turn.count)}
          vessel={vessel}
          enter={turn.count > 0}
          status={status}
          reducedMotion={reducedMotion}
          loop={loop}
        />
      </svg>
    </div>
  )
}
