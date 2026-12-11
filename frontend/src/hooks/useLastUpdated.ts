import { useEffect, useReducer } from 'react'

let lastUpdated = Date.now()
const listeners = new Set<() => void>()

export function touchLastUpdated(): void {
  lastUpdated = Date.now()
  listeners.forEach((l) => l())
}

export function useLastUpdated(): number {
  const [, force] = useReducer((x: number) => x + 1, 0)
  useEffect(() => {
    const listener = () => force()
    listeners.add(listener)
    return () => { listeners.delete(listener) }
  }, [])
  return lastUpdated
}