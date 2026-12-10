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

export interface TimesheetUserRef {
  id: string
  username: string
  full_name: string
  staff_unit_id: string | null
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
  work_location: TimesheetRef | null
  audit_grade: TimesheetRef | null
  hr_status: TimesheetRef | null
  reviewed_by: TimesheetUserRef | null
  entered_by_user_id: string | null
  entered_by: TimesheetUserRef | null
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

export interface TimesheetStaffHeader {
  id: string
  code: string
  full_name: string
  audit_grade_id: string | null
  audit_grade: string | null
  default_approver_id: string | null
  default_approver: string | null
}

export interface MyTimesheet {
  staff: TimesheetStaffHeader
  standard_day_hours: number
  entries: TimesheetEntry[]
}

export interface TimesheetAccess {
  own_staff_id: string | null
  can_view_team: boolean
  can_review_team: boolean
  staff: TimesheetStaffHeader[]
}

export function getTimesheetAccess() {
  return $attendanceApi<TimesheetAccess>('/timesheets/access')
}

/** staffUnitId opens a team member's Daily Timesheet; omit it for your own. */
function staffParams(staffUnitId?: string | null) {
  return staffUnitId ? { staff_unit_id: staffUnitId } : {}
}

export function getMyTimesheet(dateFrom: string, dateTo: string, staffUnitId?: string | null) {
  return $attendanceApi<MyTimesheet>('/timesheets/mine', {
    params: { date_from: dateFrom, date_to: dateTo, ...staffParams(staffUnitId) },
  })
}

export function createMyEntry(payload: TimesheetEntryInput, staffUnitId?: string | null) {
  return $attendanceApi<TimesheetEntry>('/timesheets/mine', {
    method: 'POST',
    body: payload,
    params: staffParams(staffUnitId),
  })
}

export function updateMyEntry(id: string, payload: TimesheetEntryInput, staffUnitId?: string | null) {
  return $attendanceApi<TimesheetEntry>(`/timesheets/mine/${id}`, {
    method: 'PATCH',
    body: payload,
    params: staffParams(staffUnitId),
  })
}

export function deleteMyEntry(id: string, staffUnitId?: string | null) {
  return $attendanceApi<void>(`/timesheets/mine/${id}`, { method: 'DELETE', params: staffParams(staffUnitId) })
}

export interface ReviewQueueParams {
  scope: 'mine' | 'all'
  status?: TimesheetStatus | 'any'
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
  period_ot_hours: number
  to_date_hours: number
  remaining_hours: number | null
  budget_used: number | null
  phase_1_2_hours: number
  phase_3_hours: number
  phase_4_hours: number
  phase_5_hours: number
  phase_6_hours: number
}

export interface TimesheetDashboardCategory {
  label: string
  normal_hours: number
  ot_hours: number
  total_hours: number
  share: number | null
  entry_count: number
}

export interface TimesheetDashboardSplit {
  label: string
  pie_hours: number
  non_pie_hours: number
  total_hours: number
  share: number | null
}

export interface TimesheetDashboardReconciliation {
  ot_hours: number
  otl_hours: number
  net_ot_hours: number
  cpd_hours: number
  annual_leave_hours: number
  study_exam_hours: number
  sick_other_hours: number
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
  by_category: TimesheetDashboardCategory[]
  reconciliation: TimesheetDashboardReconciliation
  by_phase: TimesheetDashboardSplit[]
  by_role: TimesheetDashboardSplit[]
  leadership_ratio: number | null
  by_staff: TimesheetDashboardStaff[]
  by_job: TimesheetDashboardJob[]
  alert_lines: TimesheetEntry[]
}

export function getTimesheetDashboard(params: TimesheetDashboardParams) {
  return $attendanceApi<TimesheetDashboard>('/timesheets/dashboard', { params: { ...params } })
}

export function submitMyEntries(dateFrom: string, dateTo: string, staffUnitId?: string | null) {
  return $attendanceApi<TimesheetEntry[]>('/timesheets/mine/submit', {
    method: 'POST',
    body: { date_from: dateFrom, date_to: dateTo },
    params: staffParams(staffUnitId),
  })
}
