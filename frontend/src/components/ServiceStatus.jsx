import { useEffect, useState } from 'react'
import { API_URL, getHealth } from '../api.js'

const RETRY_MS = 4_000

// Says whether the answer service is reachable; keeps checking until it is (it needs a while to start).
export default function ServiceStatus() {
  const [state, setState] = useState({ phase: 'checking' })

  useEffect(() => {
    let timer
    let stopped = false
    async function check() {
      const health = await getHealth()
      if (stopped) return
      if (health) {
        setState({ phase: 'ready', documents: health.documents })
      } else {
        setState({ phase: 'down' })
        timer = setTimeout(check, RETRY_MS)
      }
    }
    check()
    return () => {
      stopped = true
      clearTimeout(timer)
    }
  }, [])

  return (
    <p className={`service-status service-${state.phase}`} role="status">
      {state.phase === 'checking' && 'Connecting to the answer service…'}
      {state.phase === 'ready' && `Ready. Searching ${state.documents} official documents.`}
      {state.phase === 'down' && `The answer service at ${API_URL} is not reachable yet. Checking again…`}
    </p>
  )
}
