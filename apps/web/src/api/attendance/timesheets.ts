import { $attendanceApi } from '@/utils/attendanceApi'

export type TimesheetStatus = 'draft' | 'submitted' | 'approved' | 'queried'

export interface TimesheetAlert {
  code: string
  message: string
}

export interface TimesheetRef {
  id: string
  label: string
  code: string | null
  system_key: string | null
}

export interface TimesheetPersonRef {
  id: string
  code: string
  full_name: string
}

export interface TimesheetEntry {
  id: string
  staff_unit_id: string
  work_date: string
  category_id: string
  job_id: string | null
  activity_id: string | null
  role_id: string | null
  phase_id: string | null
  work_location_id: string | null
  audit_grade_id: string | null
  normal_hours: number
  ot_hours: number
  total_hours: number
  is_chargeable: boolean
  description: string | null
  status: TimesheetStatus
  submitted_at: string | null
  approver_unit_id: string | null
  reviewed_at: string | null
  review_note: string | null
  hr_status_id: string | null
  staff: TimesheetPersonRef | null
  approver: TimesheetPersonRef | null
  job: {
    id: string
    code: string
    engagement: string
    entity_category: 'pie' | 'non_pie'
    report_date: string | null
    client: TimesheetPersonRef | null
  } | null
  category: TimesheetRef | null
  activity: TimesheetRef | null
  role: TimesheetRef | null
  phase: TimesheetRef | null
  alerts: TimesheetAlert[]
}

export interface TimesheetEntryInput {
  work_date: string
  category_id: string
  job_id: string | null
  activity_id: string | null
  role_id: string | null
  phase_id: string | null
  work_location_id: string | null
  normal_hours: number
  ot_hours: number
  description: string | null
}

export interface MyTimesheet {
  staff: {
    id: string
    code: string
    full_name: string
    audit_grade_id: string | null
    audit_grade: string | null
    default_approver_id: string | null
    default_approver: string | null
  }
  standard_day_hours: number
  entries: TimesheetEntry[]
}

export interface MyTimesheetProfile {
  full_name: string
  code: string
  audit_grade_id: string | null
  default_approver_id: string | null
}

export function updateMyProfile(payload: MyTimesheetProfile) {
  return $attendanceApi<MyTimesheet['staff']>('/timesheets/mine/profile', { method: 'PATCH', body: payload })
}

export function getMyTimesheet(dateFrom: string, dateTo: string) {
  return $attendanceApi<MyTimesheet>('/timesheets/mine', { params: { date_from: dateFrom, date_to: dateTo } })
}

export function createMyEntry(payload: TimesheetEntryInput) {
  return $attendanceApi<TimesheetEntry>('/timesheets/mine', { method: 'POST', body: payload })
}

export function updateMyEntry(id: string, payload: TimesheetEntryInput) {
  return $attendanceApi<TimesheetEntry>(`/timesheets/mine/${id}`, { method: 'PATCH', body: payload })
}

export function deleteMyEntry(id: string) {
  return $attendanceApi<void>(`/timesheets/mine/${id}`, { method: 'DELETE' })
}

export interface ReviewQueueParams {
  scope: 'mine' | 'all'
  status?: TimesheetStatus
  date_from?: string
  date_to?: string
  staff_unit_id?: string
}

export function getReviewQueue(params: ReviewQueueParams) {
  return $attendanceApi<TimesheetEntry[]>('/timesheets/review', { params: { ...params } })
}

export function approveEntries(ids: string[], note: string | null) {
  return $attendanceApi<TimesheetEntry[]>('/timesheets/review/approve', { method: 'POST', body: { ids, note } })
}

export function queryEntries(ids: string[], note: string) {
  return $attendanceApi<TimesheetEntry[]>('/timesheets/review/query', { method: 'POST', body: { ids, note } })
}

export function setEntryHrStatus(id: string, hrStatusId: string | null) {
  return $attendanceApi<TimesheetEntry>(`/timesheets/review/${id}/hr`, {
    method: 'PATCH',
    body: { hr_status_id: hrStatusId },
  })
}

export interface TimesheetDashboardParams {
  date_from: string
  date_to: string
  location_id?: string
  staff_unit_id?: string
  job_id?: string
  include_drafts?: boolean
}

export interface TimesheetDashboardStaff {
  staff: TimesheetPersonRef
  total_hours: number
  chargeable_hours: number
  ot_hours: number
  training_hours: number
  otl_taken_hours: number
  otl_balance_hours: number
  utilisation: number | null
  alert_count: number
}

export interface TimesheetDashboardJob {
  job: NonNullable<TimesheetEntry['job']>
  budget_hours: number | null
  period_hours: number
  to_date_hours: number
  remaining_hours: number | null
}

export interface TimesheetDashboard {
  date_from: string
  date_to: string
  totals: {
    line_count: number
    total_hours: number
    chargeable_hours: number
    pie_hours: number
    ot_hours: number
    utilisation: number | null
    alert_count: number
  }
  by_staff: TimesheetDashboardStaff[]
  by_job: TimesheetDashboardJob[]
  alert_lines: TimesheetEntry[]
}

export function getTimesheetDashboard(params: TimesheetDashboardParams) {
  return $attendanceApi<TimesheetDashboard>('/timesheets/dashboard', { params: { ...params } })
}

export function submitMyEntries(dateFrom: string, dateTo: string) {
  return $attendanceApi<TimesheetEntry[]>('/timesheets/mine/submit', {
    method: 'POST',
    body: { date_from: dateFrom, date_to: dateTo },
  })
}
