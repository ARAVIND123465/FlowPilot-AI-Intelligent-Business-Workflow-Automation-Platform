import axios, { type InternalAxiosRequestConfig } from 'axios'
import { ApiClientError, normalizeApiError } from '../utils/apiError'

const DEFAULT_API_BASE_URL = 'http://127.0.0.1:8000'
const DEFAULT_REQUEST_TIMEOUT_MS = 8000

export function resolveApiBaseUrl(): string {
  const configured = import.meta.env.VITE_API_BASE_URL
  if (typeof configured === 'string' && configured.trim().length > 0) {
    return configured.trim().replace(/\/+$/, '')
  }
  return DEFAULT_API_BASE_URL
}

/**
 * Centralized Axios client configured from VITE_API_BASE_URL with timeout,
 * JSON headers, future auth interceptor slot, and normalized error handling.
 */
export const apiClient = axios.create({
  baseURL: resolveApiBaseUrl(),
  timeout: DEFAULT_REQUEST_TIMEOUT_MS,
  headers: {
    'Content-Type': 'application/json',
    Accept: 'application/json',
  },
})

// Request interceptor structured for future authentication header injection (no JWT yet)
apiClient.interceptors.request.use(
  (config: InternalAxiosRequestConfig) => {
    // Future phase: attach Authorization Bearer token here when auth is implemented.
    return config
  },
  (error: unknown) => Promise.reject(new ApiClientError(normalizeApiError(error))),
)

// Response interceptor normalizing all network, timeout, and HTTP status errors
apiClient.interceptors.response.use(
  (response) => response,
  (error: unknown) => Promise.reject(new ApiClientError(normalizeApiError(error))),
)
