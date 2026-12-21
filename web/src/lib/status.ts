import { useCallback, useEffect, useRef, useState } from 'react'

// Saved / Applied / Hidden, kept only in this browser. Same key as the old dashboard,
// so nothing marked before is lost.
export type Status = 'saved' | 'applied' | 'hidden'
const KEY = 'jt.status.v1'

function load(): Record<string, Status> {
  try {
    return JSON.parse(localStorage.getItem(KEY) ?? '{}') ?? {}
  } catch {
    return {}
  }
}

export function useStatus() {
  const [status, setAll] = useState<Record<string, Status>>(load)

  useEffect(() => {
    localStorage.setItem(KEY, JSON.stringify(status))
  }, [status])

  // Other tabs of the dashboard stay in sync.
  useEffect(() => {
    const onStorage = (e: StorageEvent) => {
      if (e.key === KEY) setAll(load())
    }
    window.addEventListener('storage', onStorage)
    return () => window.removeEventListener('storage', onStorage)
  }, [])

  const latest = useRef(status)
  latest.current = status

  /** Toggle a status; returns the previous one (for "undo"). */
  const toggle = useCallback((uid: string, value: Status) => {
    const previous = latest.current[uid]
    setAll(current => {
      const next = { ...current }
      if (next[uid] === value) delete next[uid]
      else next[uid] = value
      return next
    })
    return previous
  }, [])

  const restore = useCallback((uid: string, value: Status | undefined) => {
    setAll(current => {
      const next = { ...current }
      if (value) next[uid] = value
      else delete next[uid]
      return next
    })
  }, [])

  return { status, toggle, restore }
}
