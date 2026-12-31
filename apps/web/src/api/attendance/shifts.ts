import { $attendanceApi } from '@/utils/attendanceApi'

/** Reusable preset, e.g. "Morning 09:00–13:00". Times are "HH:MM:SS" from the API. */
export interface ShiftTemplate {
  id: string
  location_id: string | null
  name: string
  start_time: string
  end_time: string
  color: string
  sort_order: number
  created_at: string
  updated_at: string
}

export interface ShiftTemplatePayload {
  location_id?: string | null
  name: string
  start_time: string
  end_time: string
  color: string
  sort_order?: number
}

/** One scheduled shift for a staff unit. Record only — not used by attendance or payroll. */
export interface Shift {
  id: string
  unit_id: string
  location_id: string
  shift_date: string
  start_time: string
  end_time: string
  title: string | null
  color: string
  notes: string | null
  template_id: string | null
  client_unit_id?: string | null
  client_code?: string | null
  client_name?: string | null
  created_by_id: string | null
  updated_by_id: string | null
  created_at: string
  updated_at: string
}

export interface ShiftPayload {
  unit_id: string
  location_id: string
  shift_date: string
  start_time: string
  end_time: string
  title?: string | null
  color: string
  notes?: string | null
  template_id?: string | null
  client_unit_id?: string | null
}

// ---- Templates ----

export async function listShiftTemplates(locationId?: string | null): Promise<ShiftTemplate[]> {
  return await $attendanceApi('/shift-templates', { params: locationId ? { location_id: locationId } : {} })
}

export async function createShiftTemplate(payload: ShiftTemplatePayload): Promise<ShiftTemplate> {
  return await $attendanceApi('/shift-templates', { method: 'POST', body: payload })
}

export async function updateShiftTemplate(id: string, payload: Partial<ShiftTemplatePayload>): Promise<ShiftTemplate> {
  return await $attendanceApi(`/shift-templates/${id}`, { method: 'PATCH', body: payload })
}

export async function deleteShiftTemplate(id: string): Promise<void> {
  await $attendanceApi(`/shift-templates/${id}`, { method: 'DELETE' })
}

// ---- Shifts ----

export async function listShifts(params: {
  start: string
  end: string
  location_id?: string
  unit_id?: string
}): Promise<Shift[]> {
  return await $attendanceApi('/shifts', { params })
}

export async function createShift(payload: ShiftPayload): Promise<Shift> {
  return await $attendanceApi('/shifts', { method: 'POST', body: payload })
}

export async function updateShift(id: string, payload: Partial<ShiftPayload>): Promise<Shift> {
  return await $attendanceApi(`/shifts/${id}`, { method: 'PATCH', body: payload })
}

export async function deleteShift(id: string): Promise<void> {
  await $attendanceApi(`/shifts/${id}`, { method: 'DELETE' })
}

export interface ShiftRequest {
  id: string
  unit_id: string
  location_id: string
  shift_date: string
  start_time: string
  end_time: string
  title: string | null
  color: string
  notes: string | null
  template_id: string | null
  status: 'pending' | 'approved' | 'rejected' | 'cancelled'
  reject_reason: string | null
  shift_id: string | null
  reviewed_by_id: string | null
  reviewed_at: string | null
  created_at: string
  updated_at: string
  unit_code: string | null
  unit_name: string | null
  client_unit_id: string | null
  client_code: string | null
  client_name: string | null
}

export async function listShiftRequests(status: ShiftRequest['status'] = 'pending'): Promise<ShiftRequest[]> {
  return await $attendanceApi('/shift-requests', { params: { status } })
}

export async function approveShiftRequest(id: string): Promise<ShiftRequest> {
  return await $attendanceApi(`/shift-requests/${id}/approve`, { method: 'POST' })
}

export async function rejectShiftRequest(id: string, reason: string): Promise<ShiftRequest> {
  return await $attendanceApi(`/shift-requests/${id}/reject`, { method: 'POST', body: { reason } })
}

export async function copyShiftWeek(payload: {
  source_week_start: string
  target_week_start: string
  location_id?: string
}): Promise<{ created: number; skipped: number }> {
  return await $attendanceApi('/shifts/copy-week', { method: 'POST', body: payload })
}
