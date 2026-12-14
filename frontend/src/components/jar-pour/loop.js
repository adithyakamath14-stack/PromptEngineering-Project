// One animation loop for the vessels on the stage. It runs only while something moves and the tab is visible.
import { paint } from './paint.js'
import { isResting, stepScene } from './scene.js'

export function createLoop() {
  const actors = new Map() // svg group -> scene
  let frame = 0
  let last = 0

  // shown on the stage as data-loop, so that a check can see that the loop does stop
  const mark = (running) => {
    for (const root of actors.keys()) {
      const stage = root.closest('.jar-stage')
      if (stage) stage.dataset.loop = running ? 'running' : 'idle'
    }
  }

  function tick(now) {
    const dt = (now - last) / 1000
    last = now
    let moving = false
    for (const [root, scene] of actors) {
      stepScene(scene, dt)
      paint(root, scene)
      if (!isResting(scene)) moving = true
    }
    frame = moving ? requestAnimationFrame(tick) : 0
    if (!moving) mark(false)
  }

  function wake() {
    if (frame || document.hidden || !actors.size) return
    last = performance.now()
    frame = requestAnimationFrame(tick)
    mark(true)
  }

  function stop() {
    cancelAnimationFrame(frame)
    frame = 0
    mark(false)
  }

  const onVisibility = () => (document.hidden ? stop() : wake())

  /** Adds a vessel; returns the function that removes it. */
  function add(root, scene) {
    if (!actors.size) document.addEventListener('visibilitychange', onVisibility)
    actors.set(root, scene)
    paint(root, scene)
    wake()
    return () => {
      actors.delete(root)
      if (actors.size) return
      stop()
      document.removeEventListener('visibilitychange', onVisibility)
    }
  }

  return { add, wake }
}
