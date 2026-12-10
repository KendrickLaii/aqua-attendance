import { $attendanceApi } from '@/utils/attendanceApi'

export type JobListKey = 'grade' | 'role' | 'category' | 'phase' | 'location' | 'hr_status' | 'activity'

export interface JobListItem {
  id: string
  list_key: JobListKey
  label: string
  code: string | null
  system_key: string | null
  parent_id: string | null
  is_chargeable: boolean
  can_supervise: boolean
  sort_order: number
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface JobListItemPayload {
  list_key: JobListKey
  label: string
  code?: string | null
  parent_id?: string | null
  is_chargeable?: boolean
  can_supervise?: boolean
  sort_order?: number
  is_active?: boolean
}

export type JobListItemUpdate = Partial<Omit<JobListItemPayload, 'list_key'>>

export function listJobListItems(params: { list_key?: JobListKey; include_inactive?: boolean } = {}) {
  return $attendanceApi<JobListItem[]>('/job-lists', { params })
}

export function createJobListItem(payload: JobListItemPayload) {
  return $attendanceApi<JobListItem>('/job-lists', { method: 'POST', body: payload })
}

export function updateJobListItem(id: string, payload: JobListItemUpdate) {
  return $attendanceApi<JobListItem>(`/job-lists/${id}`, { method: 'PATCH', body: payload })
}

export function deleteJobListItem(id: string) {
  return $attendanceApi<void>(`/job-lists/${id}`, { method: 'DELETE' })
}
