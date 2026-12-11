import { useCallback, useEffect, useRef, useState } from 'react'
import { checkSystemHealth } from '../api/health.api'
import type { SystemHealthSnapshot } from '../types/api.types'

const INITIAL_SNAPSHOT: SystemHealthSnapshot = {
  backendStatus: 'checking',
  databaseStatus: 'checking',
  apiName: null,
  apiVersion: null,
  environment: null,
  backendError: null,
  databaseError: null,
  lastCheckedAt: null,
}

/**
 * Reusable hook that queries FastAPI and PostgreSQL health endpoints
 * and exposes live connectivity status plus a manual retry trigger.
 */
export function useSystemHealth() {
  const [health, setHealth] = useState<SystemHealthSnapshot>(INITIAL_SNAPSHOT)
  const [isLoading, setIsLoading] = useState(true)
  const isMountedRef = useRef(true)

  const checkNow = useCallback(async () => {
    setIsLoading(true)
    setHealth((prev) => ({
      ...prev,
      backendStatus: 'checking',
      databaseStatus: 'checking',
    }))

    const snapshot = await checkSystemHealth()
    if (!isMountedRef.current) return

    setHealth(snapshot)
    setIsLoading(false)
  }, [])

  useEffect(() => {
    isMountedRef.current = true
    const timer = window.setTimeout(() => {
      void checkNow()
    }, 0)

    return () => {
      isMountedRef.current = false
      window.clearTimeout(timer)
    }
  }, [checkNow])

  return {
    health,
    isLoading,
    checkNow,
  }
}
