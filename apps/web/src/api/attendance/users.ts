import type { AttendanceUser } from './auth'
import { $attendanceApi } from '@/utils/attendanceApi'
import { type AttendanceListResult, fetchAttendanceListWithTotal } from '@/utils/attendanceListApi'

export async function listUsers(params?: {
  role?: string
  is_active?: boolean
  search?: string
  page?: number
  page_size?: number
}): Promise<AttendanceUser[]> {
  const result = await listUsersWithTotal(params)

  return result.items
}

export async function listUsersWithTotal(params?: {
  role?: string
  is_hr_reviewer?: boolean
  is_active?: boolean
  location_id?: string
  search?: string
  page?: number
  page_size?: number
}): Promise<AttendanceListResult<AttendanceUser>> {
  return await fetchAttendanceListWithTotal<AttendanceUser>('/users', params)
}

export async function createUser(payload: {
  username: string
  email: string
  password: string
  full_name: string
  role?: string
  location_ids?: string[]
  staff_unit_id?: string | null
  is_hr_reviewer?: boolean
  hr_can_review_own?: boolean
}): Promise<AttendanceUser> {
  return await $attendanceApi('/users', { method: 'POST', body: payload })
}

export async function updateUser(userId: string, payload: {
  email?: string
  password?: string
  full_name?: string
  role?: string
  is_active?: boolean
  location_ids?: string[]
  staff_unit_id?: string | null
  is_hr_reviewer?: boolean
  hr_can_review_own?: boolean
}): Promise<AttendanceUser> {
  return await $attendanceApi(`/users/${userId}`, { method: 'PATCH', body: payload })
}

export async function deleteUser(userId: string): Promise<void> {
  await $attendanceApi(`/users/${userId}`, { method: 'DELETE' })
}
