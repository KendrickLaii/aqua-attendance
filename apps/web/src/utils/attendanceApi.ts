import { FetchError, ofetch } from 'ofetch'
import { STAFF_PORTAL_PATH, STAFF_TOKEN_COOKIE, clearAttendanceSessionCookies, isStaffPortal } from '@/utils/attendanceSession'

const getBaseURL = (): string =>
  import.meta.env.VITE_ATTENDANCE_API_URL || 'http://localhost:8000/api'

function redirectToLogin() {
  if (typeof window !== 'undefined')
    window.location.href = '/attendance/login'
}

/**
 * Normalize headers then set Authorization from the latest cookie every time —
 * reused options objects can otherwise keep a stale Bearer after refresh.
 */
function attachAttendanceAuthHeaders(options: { headers?: HeadersInit }) {
  const headers = new Headers(options.headers ?? undefined)

  headers.delete('Authorization')
  headers.delete('authorization')

  const accessToken = useCookie(isStaffPortal() ? STAFF_TOKEN_COOKIE : 'accessToken').value
  if (accessToken)
    headers.set('Authorization', `Bearer ${accessToken}`)

  options.headers = headers
}

function isAttendanceAuthRequestUrl(request: Parameters<typeof ofetch>[0]): boolean {
  const s
    = typeof request === 'string'
      ? request
      : request instanceof Request
        ? request.url
        : typeof (request as any)?.toString === 'function'
          ? String(request)
          : ''

  return (
    s.includes('/auth/login')
    || s.includes('/auth/register')
    || s.includes('/auth/refresh')
    || s.includes('/auth/change-password')
    || s.includes('/auth/logout')
  )
}

let attendanceRefreshing: Promise<boolean> | null = null

const REFRESH_RETRY_DELAYS_MS = [1000, 3000]

/** Rate limits, outages and network drops; these do not end the session. */
export function isTransientApiError(error: unknown): boolean {
  if (!(error instanceof FetchError))
    return false

  return !error.status || error.status === 429 || error.status >= 500
}

async function requestRefreshedTokens(refreshToken: string | null | undefined) {
  for (let attempt = 0; ; attempt++) {
    try {
      return await ofetch<{ access_token: string; refresh_token: string }>(
        `${getBaseURL()}/auth/refresh`,
        {
          method: 'POST',
          credentials: 'include',
          body: refreshToken ? { refresh_token: refreshToken } : {},
        },
      )
    }
    catch (error) {
      if (!isTransientApiError(error) || attempt >= REFRESH_RETRY_DELAYS_MS.length)
        throw error
      await new Promise(resolve => setTimeout(resolve, REFRESH_RETRY_DELAYS_MS[attempt]))
    }
  }
}

/**
 * Single-flight token refresh. Concurrent 401s share one /auth/refresh call so
 * the server's consume-once rotation doesn't invalidate parallel refreshes and
 * force a spurious logout / redirect to login.
 */
function refreshAttendanceTokens(): Promise<boolean> {
  if (attendanceRefreshing)
    return attendanceRefreshing

  attendanceRefreshing = (async (): Promise<boolean> => {
    const refreshToken = useCookie('refreshToken').value

    try {
      const data = await requestRefreshedTokens(refreshToken)

      useCookie('accessToken').value = data.access_token
      useCookie('refreshToken').value = null

      return true
    }
    catch (error) {
      if (isTransientApiError(error))
        throw error

      clearAttendanceSessionCookies()
      redirectToLogin()

      // Stay pending so every in-flight request waits for the navigation
      // instead of each one surfacing its own session error.
      return new Promise<boolean>(() => {})
    }
  })()

  const release = () => {
    attendanceRefreshing = null
  }

  attendanceRefreshing.then(release, release)

  return attendanceRefreshing
}

/** Single-flight inner client (401 handling is in $attendanceApi wrapper). */
const attendanceOfetch = ofetch.create({
  baseURL: getBaseURL(),
  credentials: 'include',
  async onRequest({ options }) {
    // The staff portal must never fall back to an office session cookie.
    if (isStaffPortal())
      options.credentials = 'omit'
    attachAttendanceAuthHeaders(options)
  },
})

export async function $attendanceApi<T = unknown>(
  request: Parameters<typeof attendanceOfetch>[0],
  options?: Parameters<typeof attendanceOfetch>[1],
): Promise<T> {
  const invoke = (): Promise<T> => attendanceOfetch<T>(request, options as any)

  try {
    return await invoke()
  }
  catch (error) {
    if (!(error instanceof FetchError))
      throw error

    const unauthorizedStatus
      = typeof error.status === 'number'
        ? error.status
        : 'statusCode' in error && typeof (error as { statusCode?: number }).statusCode === 'number'
          ? (error as { statusCode: number }).statusCode
          : undefined

    if (unauthorizedStatus !== 401)
      throw error

    // PIN sessions have no refresh; reloading shows the staff sign-in again.
    if (isStaffPortal()) {
      useCookie(STAFF_TOKEN_COOKIE).value = null
      window.location.href = STAFF_PORTAL_PATH

      return new Promise<T>(() => {})
    }

    if (!isAttendanceAuthRequestUrl(request)) {
      const refreshed = await refreshAttendanceTokens()
      if (!refreshed)
        throw error

      try {
        return await invoke()
      }
      catch (retryError) {
        throw retryError
      }
    }

    throw error
  }
}
