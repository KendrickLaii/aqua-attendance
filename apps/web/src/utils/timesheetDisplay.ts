import type { TimesheetEntry, TimesheetStatus } from '@/api/attendance/timesheets'

const WEEKDAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']

export function weekdayLabel(isoDate: string): string {
  return WEEKDAYS[new Date(`${isoDate}T00:00:00`).getDay()]
}

/** Who typed the line, when it was not the staff member. */
export function enteredOnBehalfBy(entry: TimesheetEntry): string | null {
  const by = entry.entered_by
  if (!by || by.staff_unit_id === entry.staff_unit_id)
    return null

  return by.full_name || by.username
}

export function timesheetStatusLabel(status: TimesheetStatus): string {
  return { draft: 'Draft', submitted: 'Submitted', approved: 'Approved', queried: 'Queried' }[status]
}

export function timesheetStatusColor(status: TimesheetStatus): string | undefined {
  return { draft: undefined, submitted: 'info', approved: 'success', queried: 'warning' }[status]
}

/** Engagement / Activity ID with the company or activity name, as on the Excel sheet. */
export function timesheetWorkLabel(entry: TimesheetEntry): string {
  if (entry.job)
    return `${entry.job.code} · ${entry.job.client?.full_name ?? ''}`

  return entry.activity ? `${entry.activity.code} · ${entry.activity.label}` : '—'
}
