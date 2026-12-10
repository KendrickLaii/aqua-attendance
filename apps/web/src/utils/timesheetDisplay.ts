import type { TimesheetStatus } from '@/api/attendance/timesheets'

const WEEKDAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']

export function weekdayLabel(isoDate: string): string {
  return WEEKDAYS[new Date(`${isoDate}T00:00:00`).getDay()]
}

export function timesheetStatusLabel(status: TimesheetStatus): string {
  return { draft: 'Draft', submitted: 'Submitted', approved: 'Approved', queried: 'Queried' }[status]
}

export function timesheetStatusColor(status: TimesheetStatus): string | undefined {
  return { draft: undefined, submitted: 'info', approved: 'success', queried: 'warning' }[status]
}
