import type { TimesheetStatus } from '@/api/attendance/timesheets'

const WEEKDAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']

export function toIsoDate(d: Date): string {
  const month = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')

  return `${d.getFullYear()}-${month}-${day}`
}

export function addDays(d: Date, days: number): Date {
  const next = new Date(d)

  next.setDate(next.getDate() + days)

  return next
}

export function mondayOf(d: Date): Date {
  const offset = (d.getDay() + 6) % 7

  return addDays(d, -offset)
}

export function weekdayLabel(isoDate: string): string {
  return WEEKDAYS[new Date(`${isoDate}T00:00:00`).getDay()]
}

export function timesheetStatusLabel(status: TimesheetStatus): string {
  return { draft: 'Draft', submitted: 'Submitted', approved: 'Approved', queried: 'Queried' }[status]
}

export function timesheetStatusColor(status: TimesheetStatus): string | undefined {
  return { draft: undefined, submitted: 'info', approved: 'success', queried: 'warning' }[status]
}
