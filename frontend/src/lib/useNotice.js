import { useCallback, useEffect, useState } from 'react'
import { getNotice } from '../api.js'

const RETRY_MS = 4_000

/** [the privacy notice or null while loading, reload()]; keeps trying until the server answers. */
export default function useNotice() {
  const [notice, setNotice] = useState(null)
  const [round, setRound] = useState(0)

  useEffect(() => {
    let timer
    let stopped = false
    function load() {
      getNotice().then((body) => {
        if (stopped) return
        if (body) setNotice(body)
        else timer = setTimeout(load, RETRY_MS)
      })
    }
    load()
    return () => {
      stopped = true
      clearTimeout(timer)
    }
  }, [round])

  const reload = useCallback(() => {
    setNotice(null)
    setRound((r) => r + 1)
  }, [])

  return [notice, reload]
}
