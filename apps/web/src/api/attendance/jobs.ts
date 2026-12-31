import { $attendanceApi } from '@/utils/attendanceApi'
import { type AttendanceListResult, fetchAllAttendancePages, fetchAttendanceListWithTotal } from '@/utils/attendanceListApi'

export type JobEntityCategory = 'pie' | 'non_pie'
export type JobStatus = 'active' | 'closed'

export interface JobPersonRef {
  id: string
  code: string
  full_name: string
}

export interface Job {
  id: string
  location_id: string
  client_id: string
  code: string
  engagement: string
  entity_category: JobEntityCategory
  stock_code: string | null
  year_end: string | null
  partner_id: string | null
  eqr_id: string | null
  manager_id: string | null
  budget_hours: number | null
  report_date: string | null
  archive_deadline: string | null
  status: JobStatus
  notes: string | null
  location: { id: string; name_en: string | null; name_zh: string | null } | null
  client: JobPersonRef | null
  partner: JobPersonRef | null
  eqr: JobPersonRef | null
  manager: JobPersonRef | null
  created_at: string
  updated_at: string
}

export interface JobPayload {
  location_id: string
  client_id: string
  code: string
  engagement: string
  entity_category: JobEntityCategory
  stock_code: string | null
  year_end: string | null
  partner_id: string | null
  eqr_id: string | null
  manager_id: string | null
  budget_hours: number | null
  report_date: string | null
  status: JobStatus
  notes: string | null
}

export interface JobListParams {
  location_id?: string
  client_id?: string
  entity_category?: JobEntityCategory
  status?: JobStatus
  search?: string
  page?: number
  page_size?: number
}

export function listJobsWithTotal(params: JobListParams = {}): Promise<AttendanceListResult<Job>> {
  return fetchAttendanceListWithTotal<Job>('/jobs', { ...params })
}

export async function listAllJobs(params: Omit<JobListParams, 'page' | 'page_size'> = {}): Promise<Job[]> {
  const result = await fetchAllAttendancePages<Job>('/jobs', { ...params })

  return result.items
}

export function createJob(payload: JobPayload) {
  return $attendanceApi<Job>('/jobs', { method: 'POST', body: payload })
}

export function updateJob(id: string, payload: Partial<JobPayload>) {
  return $attendanceApi<Job>(`/jobs/${id}`, { method: 'PATCH', body: payload })
}

export function deleteJob(id: string) {
  return $attendanceApi<void>(`/jobs/${id}`, { method: 'DELETE' })
}
