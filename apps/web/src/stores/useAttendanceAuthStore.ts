import { defineStore } from 'pinia'
import { attendanceGetMe, attendanceLogin, attendanceLogout } from '@/api/attendance/auth'
import type { AttendanceLoginPayload, AttendanceUser } from '@/api/attendance/auth'
import { isTransientApiError } from '@/utils/attendanceApi'
import { clearAttendanceSessionCookies } from '@/utils/attendanceSession'

export const useAttendanceAuthStore = defineStore('attendanceAuth', {
  state: () => ({
    user: null as AttendanceUser | null,
    isLoggedIn: false,
  }),
  getters: {
    role: state => state.user?.role ?? null,
    isAdmin: state => state.user?.role === 'admin' || state.user?.role === 'superadmin',
    isSuperAdmin: state => state.user?.role === 'superadmin',
    canHrReview: state => state.user?.role === 'superadmin' || !!state.user?.is_hr_reviewer,
  },
  actions: {
    async login(payload: AttendanceLoginPayload) {
      const tokens = await attendanceLogin(payload)

      useCookie('accessToken').value = tokens.access_token
      useCookie('refreshToken').value = null

      const me = await attendanceGetMe()

      this.user = me
      this.isLoggedIn = true

      // Template-compatible shape so navbar + CASL work without mirroring
      useCookie('userData').value = JSON.stringify({
        id: me.id,
        username: me.username,
        role: me.role,
        fullName: me.full_name,
        location_ids: me.location_ids ?? [],
        sees_all_teams: me.sees_all_teams ?? false,
        is_hr_reviewer: me.is_hr_reviewer ?? false,
      })
    },
    async logout() {
      try {
        await attendanceLogout(useCookie('refreshToken').value)
      }
      catch {
        // still clear local session if API is down or token already invalid
      }
      clearAttendanceSessionCookies()
      this.user = null
      this.isLoggedIn = false
    },
    restoreSession() {
      const raw = useCookie('userData').value
      const token = useCookie('accessToken').value
      if (raw && token) {
        try {
          const parsed = typeof raw === 'string' ? JSON.parse(raw) : raw

          // Normalise template shape (fullName) back to API shape (full_name)
          this.user = {
            ...parsed,
            full_name: parsed.fullName ?? parsed.full_name ?? '',
            email: parsed.email ?? '',
            is_active: parsed.is_active ?? true,
            created_at: parsed.created_at ?? '',
            updated_at: parsed.updated_at ?? '',
          } as AttendanceUser
          this.isLoggedIn = true
        }
        catch {
          this.logout()
        }
      }
    },
    async hydrateSession() {
      this.restoreSession()
      if (!this.isLoggedIn)
        return false
      try {
        const me = await attendanceGetMe()
        if (!me.is_active) {
          await this.logout()

          return false
        }
        this.user = me
        this.isLoggedIn = true
        useCookie('userData').value = JSON.stringify({
          id: me.id,
          username: me.username,
          role: me.role,
          fullName: me.full_name,
          location_ids: me.location_ids ?? [],
          sees_all_teams: me.sees_all_teams ?? false,
          is_hr_reviewer: me.is_hr_reviewer ?? false,
        })

        return true
      }
      catch (error) {
        // A busy or unreachable server is not a sign-out; keep the restored session.
        if (isTransientApiError(error))
          return true

        await this.logout()

        return false
      }
    },
  },
})
