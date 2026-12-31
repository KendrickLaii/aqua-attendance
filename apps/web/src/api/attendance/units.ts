import { $attendanceApi } from '@/utils/attendanceApi'
import { type AttendanceListResult, fetchAllAttendancePages, fetchAttendanceListWithTotal } from '@/utils/attendanceListApi'

export interface UnitLocationRef {
  id: string
  code: string | null
  name_zh: string
  name_en: string
}

export interface GuardianInfo {
  name?: string | null
  relationship?: string | null
  phone?: string | null
}

export interface StudentProfileOut {
  id: string
  gender: string | null
  date_of_birth: string | null
  school_name: string | null
  grade_class: string | null
  entity_category: 'pie' | 'non_pie' | null
  stock_code: string | null
  student_id: string | null
  guardians: Record<string, unknown> | null
  academic_notes: string | null
}

export interface StaffProfileOut {
  id: string
  gender: string | null
  date_of_birth: string | null
  employee_id: string | null
  employment_type: string | null
  department: string | null
  position: string | null
  salary_grade: string | null
  pay_type: string | null
  hourly_rate: number | null
  monthly_salary: number | null
  ot_multiplier: number | null
  commission_rate: number | null
  work_schedule: string | null
  supervisor_id: string | null
  audit_grade_id: string | null
  default_approver_id: string | null
  approver_ids?: string[]
  requires_timesheet?: boolean
  employment_notes: string | null
  can_take_attendance: boolean
  shift_pin_set: boolean
  shift_pin_set_at: string | null
}

export interface Unit {
  id: string
  code: string
  full_name: string
  english_name: string | null
  unit_type: 'student' | 'staff'
  is_active: boolean
  status: string
  attendance_status: 'checked_in' | 'checked_out'
  qr_token_version: number
  registered_location_id: string
  registered_location: UnitLocationRef | null
  scan_location_ids: string[]
  scan_locations: UnitLocationRef[]
  last_event_at: string | null
  last_event_location: string | null
  phone: string | null
  address: string | null
  email: string | null
  emergency_contact_name: string | null
  emergency_contact_phone: string | null
  photo_url: string | null
  start_date: string | null
  exit_date: string | null
  whatsapp_enabled: boolean
  remarks: string | null
  created_at: string
  updated_at: string
  student_profile: StudentProfileOut | null
  staff_profile: StaffProfileOut | null
}

export interface StudentProfileInput {
  gender?: string | null
  date_of_birth?: string | null
  school_name?: string | null
  grade_class?: string | null
  entity_category?: 'pie' | 'non_pie' | null
  stock_code?: string | null
  student_id?: string | null
  guardians?: Record<string, unknown> | null
  academic_notes?: string | null
}

export interface StaffProfileInput {
  gender?: string | null
  date_of_birth?: string | null
  employee_id?: string | null
  employment_type?: string | null
  department?: string | null
  position?: string | null
  salary_grade?: string | null
  pay_type?: string | null
  hourly_rate?: number | null
  monthly_salary?: number | null
  ot_multiplier?: number | null
  commission_rate?: number | null
  work_schedule?: string | null
  supervisor_id?: string | null
  audit_grade_id?: string | null
  default_approver_id?: string | null
  approver_ids?: string[]
  requires_timesheet?: boolean
  employment_notes?: string | null
  can_take_attendance?: boolean
}

export async function listUnits(params?: {
  unit_type?: string
  is_active?: boolean
  attendance_status?: 'checked_in' | 'checked_out'
  search?: string
  employment_type?: 'part_time' | 'full_time'
  registered_location_id?: string
  scan_location_id?: string
  page?: number
  page_size?: number
}): Promise<Unit[]> {
  const result = await listUnitsWithTotal(params)

  return result.items
}

export async function listUnitsWithTotal(params?: {
  unit_type?: string
  is_active?: boolean
  attendance_status?: 'checked_in' | 'checked_out'
  search?: string
  employment_type?: 'part_time' | 'full_time'
  registered_location_id?: string
  scan_location_id?: string
  audit_grade_id?: string
  entity_category?: 'pie' | 'non_pie'
  staff_status?: 'missing_employee_id' | 'pin_not_set' | 'no_login' | 'office_login_off'
  page?: number
  page_size?: number
}): Promise<AttendanceListResult<Unit>> {
  return await fetchAttendanceListWithTotal<Unit>('/units', params)
}

export async function listAllUnits(params?: {
  unit_type?: string
  is_active?: boolean
  attendance_status?: 'checked_in' | 'checked_out'
  search?: string
  employment_type?: 'part_time' | 'full_time'
  registered_location_id?: string
  scan_location_id?: string
}): Promise<Unit[]> {
  const result = await fetchAllAttendancePages<Unit>('/units', params)

  return result.items
}

export async function getUnit(unitId: string): Promise<Unit> {
  return await $attendanceApi(`/units/${unitId}`)
}

export async function createUnit(payload: {
  code: string
  full_name: string
  english_name?: string | null
  unit_type: 'student' | 'staff'
  is_active?: boolean
  status?: string
  registered_location_id: string
  scan_location_ids: string[]
  phone?: string | null
  address?: string | null
  email?: string | null
  emergency_contact_name?: string | null
  emergency_contact_phone?: string | null
  photo_url?: string | null
  start_date?: string | null
  exit_date?: string | null
  whatsapp_enabled?: boolean
  remarks?: string | null
  student_profile?: StudentProfileInput | null
  staff_profile?: StaffProfileInput | null
}): Promise<Unit> {
  return await $attendanceApi('/units', { method: 'POST', body: payload })
}

export async function updateUnit(unitId: string, payload: {
  code?: string
  full_name?: string
  english_name?: string | null
  unit_type?: 'student' | 'staff'
  is_active?: boolean
  status?: string
  registered_location_id?: string
  scan_location_ids?: string[]
  phone?: string | null
  address?: string | null
  email?: string | null
  emergency_contact_name?: string | null
  emergency_contact_phone?: string | null
  photo_url?: string | null
  start_date?: string | null
  exit_date?: string | null
  whatsapp_enabled?: boolean
  remarks?: string | null
  student_profile?: StudentProfileInput | null
  staff_profile?: StaffProfileInput | null
}): Promise<Unit> {
  return await $attendanceApi(`/units/${unitId}`, { method: 'PATCH', body: payload })
}

export async function deleteUnit(unitId: string): Promise<void> {
  await $attendanceApi(`/units/${unitId}`, { method: 'DELETE' })
}

export async function resetStaffShiftPin(unitId: string): Promise<{ pin: string; shift_pin_set_at: string }> {
  return await $attendanceApi(`/staff-profiles/${unitId}/shift-pin`, { method: 'POST' })
}

export async function updateStaffProfile(unitId: string, payload: StaffProfileInput): Promise<void> {
  await $attendanceApi(`/staff-profiles/${unitId}`, { method: 'PATCH', body: payload })
}

export async function updateStudentProfile(unitId: string, payload: StudentProfileInput): Promise<void> {
  await $attendanceApi(`/student-profiles/${unitId}`, { method: 'PATCH', body: payload })
}
