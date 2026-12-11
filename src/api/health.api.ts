import { apiClient } from './client'
import { API_ENDPOINTS } from './endpoints'
import type {
  ApiRootResponse,
  BackendHealthResponse,
  DatabaseHealthResponse,
  SystemHealthSnapshot,
} from '../types/api.types'
import { normalizeApiError } from '../utils/apiError'

export async function fetchApiRoot(): Promise<ApiRootResponse> {
  const { data } = await apiClient.get<ApiRootResponse>(API_ENDPOINTS.ROOT)
  return data
}

export async function fetchBackendHealth(): Promise<BackendHealthResponse> {
  const { data } = await apiClient.get<BackendHealthResponse>(
    API_ENDPOINTS.HEALTH,
  )
  return data
}

export async function fetchDatabaseHealth(): Promise<DatabaseHealthResponse> {
  const { data } = await apiClient.get<DatabaseHealthResponse>(
    API_ENDPOINTS.HEALTH_DB,
  )
  return data
}

/**
 * Query GET /, GET /health, and GET /health/db to build a live snapshot
 * of both FastAPI and PostgreSQL connectivity.
 */
export async function checkSystemHealth(): Promise<SystemHealthSnapshot> {
  const [rootResult, healthResult, dbResult] = await Promise.allSettled([
    fetchApiRoot(),
    fetchBackendHealth(),
    fetchDatabaseHealth(),
  ])

  const rootData = rootResult.status === 'fulfilled' ? rootResult.value : null
  const healthData =
    healthResult.status === 'fulfilled' ? healthResult.value : null

  const isBackendUp =
    healthData?.status === 'ok' || rootData?.status === 'running'

  const backendError = isBackendUp
    ? null
    : normalizeApiError(
        healthResult.status === 'rejected'
          ? healthResult.reason
          : rootResult.status === 'rejected'
            ? rootResult.reason
            : new Error('Backend unavailable'),
      ).message

  const isDatabaseUp =
    dbResult.status === 'fulfilled' &&
    dbResult.value.status === 'ok' &&
    dbResult.value.database === 'reachable'

  const databaseError = isDatabaseUp
    ? null
    : !isBackendUp
      ? 'Cannot check database while backend API is unavailable.'
      : normalizeApiError(
          dbResult.status === 'rejected'
            ? dbResult.reason
            : new Error('Database unavailable'),
        ).message

  return {
    backendStatus: isBackendUp ? 'connected' : 'unavailable',
    databaseStatus: isDatabaseUp ? 'connected' : 'unavailable',
    apiName: healthData?.service ?? rootData?.name ?? null,
    apiVersion: healthData?.version ?? rootData?.version ?? null,
    environment: healthData?.environment ?? null,
    backendError,
    databaseError,
    lastCheckedAt: new Intl.DateTimeFormat('en-US', {
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    }).format(new Date()),
  }
}
