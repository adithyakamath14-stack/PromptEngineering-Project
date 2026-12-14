import { useEffect, useState } from 'react'

/** Runs `load()` once and returns { status: 'loading' | 'ready' | 'failed', data }. `load` must be a stable function. */
export default function useLoaded(load) {
  const [state, setState] = useState({ status: 'loading', data: null })
  useEffect(() => {
    let stopped = false
    load().then(
      (data) => !stopped && setState({ status: 'ready', data }),
      () => !stopped && setState({ status: 'failed', data: null }),
    )
    return () => {
      stopped = true
    }
  }, [load])
  return state
}
