// Pure logic of the jar stage (no React, no DOM), so that it can be tested with node.
export const VESSELS = ['amber-jar', 'clear-jar', 'kalash', 'katori']
export const SEAL_MS = 900 // the lid takes this long to settle before onSealed is called

/** Tiny classnames helper (the source component's `cn`). */
export const cx = (...names) => names.filter(Boolean).join(' ')

/** The tab that is open chooses the vessel. */
export const vesselForPage = (page) => (page === 'register' ? 'clear-jar' : 'amber-jar')

/** What the form's state means for the stage. */
export const stageStatus = ({ failed, sealing }) => (sealing ? 'success' : failed ? 'error' : 'idle')

export function stageClasses(status, reducedMotion) {
  return cx(
    'jar-stage',
    reducedMotion && 'jar-still',
    status === 'error' && !reducedMotion && 'jar-sloshing',
    status === 'success' && 'jar-sealed',
  )
}

export const sealDelay = (reducedMotion) => (reducedMotion ? 0 : SEAL_MS)

/**
 * On success, calls onSealed once the lid has had time to close. A timer and not an animation event, so that
 * the sign-in goes on even if nothing is animated or painted. Returns a function that cancels the call.
 */
export function whenSealed(status, reducedMotion, onSealed, timers = globalThis) {
  if (status !== 'success') return () => {}
  const id = timers.setTimeout(() => onSealed(), sealDelay(reducedMotion))
  return () => timers.clearTimeout(id)
}
