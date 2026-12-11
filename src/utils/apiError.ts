import axios, { AxiosError } from 'axios'
import type { NormalizedApiError } from '../types/api.types'

/**
 * Custom Error subclass carrying normalized HTTP/network metadata
 * without exposing raw backend internals or credentials.
 */
export class ApiClientError extends Error {
  readonly status: number | null
  readonly code: string
  readonly isNetworkError: boolean
  readonly isTimeout: boolean

  constructor(normalized: NormalizedApiError) {
    super(normalized.message)
    this.name = 'ApiClientError'
    this.status = normalized.status
    this.code = normalized.code
    this.isNetworkError = normalized.isNetworkError
    this.isTimeout = normalized.isTimeout
  }
}

const HTTP_STATUS_MESSAGES: Record<number, string> = {
  400: 'The request could not be processed. Please verify your input and try again.',
  401: 'Authentication is required to access this resource.',
  403: 'You do not have permission to perform this action.',
  404: 'The requested API endpoint could not be found.',
  500: 'An unexpected server error occurred. Please try again shortly.',
  503: 'The service or database is temporarily unavailable. Please retry shortly.',
}

interface ErrorResponsePayload {
  detail?: unknown
  database?: unknown
}

/**
 * Normalize Axios / network / HTTP errors into safe, user-friendly messages.
 */
export function normalizeApiError(error: unknown): NormalizedApiError {
  if (error instanceof ApiClientError) {
    return {
      status: error.status,
      code: error.code,
      message: error.message,
      isNetworkError: error.isNetworkError,
      isTimeout: error.isTimeout,
    }
  }

  if (axios.isAxiosError(error)) {
    const axiosErr = error as AxiosError<ErrorResponsePayload>
    const code = axiosErr.code ?? 'API_ERROR'
    const isTimeout = code === 'ECONNABORTED' || code === 'ETIMEDOUT'

    if (isTimeout) {
      return {
        status: null,
        code,
        message: 'The request timed out while waiting for the server. Please try again.',
        isNetworkError: false,
        isTimeout: true,
      }
    }

    if (!axiosErr.response) {
      return {
        status: null,
        code,
        message:
          'Unable to reach the FlowPilot AI backend server. Ensure FastAPI is running and try again.',
        isNetworkError: true,
        isTimeout: false,
      }
    }

    const status = axiosErr.response.status
    const payload = axiosErr.response.data

    // Distinguish PostgreSQL unavailability cleanly without leaking raw driver info
    if (status === 503 && payload?.database === 'unavailable') {
      return {
        status,
        code: 'DATABASE_UNAVAILABLE',
        message:
          'PostgreSQL database is currently unavailable. Verify the database service is running.',
        isNetworkError: false,
        isTimeout: false,
      }
    }

    const mappedMessage =
      HTTP_STATUS_MESSAGES[status] ??
      (status >= 500
        ? HTTP_STATUS_MESSAGES[500]
        : 'An unexpected request error occurred. Please try again.')

    return {
      status,
      code: `HTTP_${status}`,
      message: mappedMessage,
      isNetworkError: false,
      isTimeout: false,
    }
  }

  return {
    status: null,
    code: 'UNKNOWN_ERROR',
    message: 'An unexpected error occurred while communicating with the server.',
    isNetworkError: false,
    isTimeout: false,
  }
}
