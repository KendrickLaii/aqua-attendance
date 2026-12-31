import type { RouteNamedMap, _RouterTyped } from 'unplugin-vue-router'
import { getAllowedRouteNames } from '@/navigation/vertical'
import { canNavigate } from '@layouts/plugins/casl'
import { loadFeatureFlags, useFeatureFlags } from '@/composables/useFeatureFlags'
import { loadBranding, useBranding } from '@/composables/useBranding'
import { getAttendanceRole, isAttendanceLoggedIn } from '@/utils/attendanceSession'

const ATTENDANCE_PUBLIC_ROUTE_NAMES = new Set(['attendance-login', 'attendance'])

// Vuexy demo pages are still on disk but are not part of the product.
const APP_PATH_PREFIXES = ['/attendance', '/staff/']
const APP_ROUTE_NAMES = new Set(['index', 'login', 'not-authorized', '$error'])

function isAppRoute(to: { path: string; name?: unknown }) {
  if (typeof to.name === 'string' && APP_ROUTE_NAMES.has(to.name))
    return true

  return APP_PATH_PREFIXES.some(prefix => to.path.startsWith(prefix))
}

function resolveAttendanceRedirectTarget(to: { query: Record<string, unknown>; fullPath: string }) {
  const raw = to.query.to

  const target = typeof raw === 'string'
    ? raw.trim()
    : Array.isArray(raw)
      ? String(raw[0] ?? '').trim()
      : ''

  if (
    target.startsWith('/attendance')
    && target !== '/attendance'
    && !target.startsWith('/attendance/login')
  )
    return target

  return { name: 'attendance-dashboard' as const }
}

export const setupGuards = (router: _RouterTyped<RouteNamedMap & { [key: string]: any }>) => {
  const allowedRouteNames = getAllowedRouteNames()
  const { featureFlags } = useFeatureFlags()
  const { brand } = useBranding()

  router.beforeEach(async to => {
    if (!isAppRoute(to))
      return { name: 'attendance-dashboard' }

    if (to.meta.public)
      return

    if (to.path.startsWith('/attendance')) {
      const routeName = typeof to.name === 'string' ? to.name : ''
      const isPublicAttendance = ATTENDANCE_PUBLIC_ROUTE_NAMES.has(routeName)
      const loggedIn = isAttendanceLoggedIn()

      if (!isPublicAttendance && !loggedIn) {
        return {
          name: 'attendance-login',
          query: to.fullPath !== '/attendance' && !to.fullPath.endsWith('/login')
            ? { to: to.fullPath }
            : undefined,
        }
      }

      if (routeName === 'attendance-login' && loggedIn)
        return resolveAttendanceRedirectTarget(to)

      if (loggedIn && to.path.startsWith('/attendance/users')) {
        const role = getAttendanceRole()
        if (role !== 'admin' && role !== 'superadmin')
          return { name: 'not-authorized' }
      }

      if (loggedIn && to.path.startsWith('/attendance/inventory')) {
        await loadFeatureFlags()
        if (!featureFlags.value.inventory)
          return { name: 'attendance-dashboard' }
      }

      if (loggedIn && to.path.startsWith('/attendance/job-management')) {
        await loadFeatureFlags()
        if (!featureFlags.value.jobManagement)
          return { name: 'attendance-dashboard' }
      }

      if (loggedIn && (
        to.path.startsWith('/attendance/qr-codes')
        || to.path.startsWith('/attendance/log')
        || to.path.startsWith('/attendance/summaries')
        || to.path.startsWith('/attendance/payroll')
        || to.path.startsWith('/attendance/courses')
        || to.path.startsWith('/attendance/invoices')
        || to.path.startsWith('/attendance/credit-notes')
        || to.path.startsWith('/attendance/receipts')
      )) {
        await loadFeatureFlags()
        if (!featureFlags.value.officeScanBilling)
          return { name: 'attendance-dashboard' }
      }

      // Brand-hidden routes: blocked pages redirect to the dashboard
      if (loggedIn && routeName) {
        await loadBranding()
        if (brand.value.hiddenRoutes.some(hidden => routeName.startsWith(hidden)))
          return { name: 'attendance-dashboard' }
      }

      return
    }

    const userDataCookie = useCookie('userData')
    const accessTokenCookie = useCookie('accessToken')
    const isLoggedIn = !!(userDataCookie.value && accessTokenCookie.value)

    if (to.meta.unauthenticatedOnly) {
      if (isLoggedIn)
        return '/'
      else
        return undefined
    }

    const bypassNavCheck = new Set(['index', 'login', 'attendance-login', 'attendance', 'not-authorized', '$error'])
    if (
      isLoggedIn
      && to.name
      && typeof to.name === 'string'
      && !bypassNavCheck.has(to.name)
      && !allowedRouteNames.has(to.name)
    )
      return { name: '$error', params: { error: 'not-found' } }

    if (!canNavigate(to) && to.matched.length) {
      return isLoggedIn
        ? { name: 'not-authorized' }
        : {
            name: 'attendance-login',
            query: {
              ...to.query,
              to: to.fullPath !== '/' ? to.path : undefined,
            },
          }
    }
  })
}
