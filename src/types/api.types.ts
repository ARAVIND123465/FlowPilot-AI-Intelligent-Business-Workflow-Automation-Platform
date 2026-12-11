/**
 * Response returned by FastAPI GET /
 */
export interface ApiRootResponse {
  name: string
  version: string
  status: string
  docs: string
}

/**
 * Response returned by FastAPI GET /health
 */
export interface BackendHealthResponse {
  status: string
  service: string
  version: string
  environment: string
}

/**
 * Response returned by FastAPI GET /health/db (200 OK or 503 Service Unavailable)
 */
export interface DatabaseHealthResponse {
  status: string
  database: 'reachable' | 'unavailable' | string
  detail?: string
}

export type ServiceConnectivity = 'checking' | 'connected' | 'unavailable'

export interface NormalizedApiError {
  status: number | null
  code: string
  message: string
  isNetworkError: boolean
  isTimeout: boolean
}

export interface SystemHealthSnapshot {
  backendStatus: ServiceConnectivity
  databaseStatus: ServiceConnectivity
  apiName: string | null
  apiVersion: string | null
  environment: string | null
  backendError: string | null
  databaseError: string | null
  lastCheckedAt: string | null
}
