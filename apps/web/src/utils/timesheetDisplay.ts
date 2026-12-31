import type { TimesheetEntry, TimesheetPersonRef, TimesheetStatus } from '@/api/attendance/timesheets'

const WEEKDAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']

export function weekdayLabel(isoDate: string): string {
  return WEEKDAYS[new Date(`${isoDate}T00:00:00`).getDay()]
}

/** Who typed the line, when it was not the staff member. */
export function enteredOnBehalfBy(entry: TimesheetEntry): string | null {
  if (entry.entered_by_name)
    return entry.entered_by_name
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

/** "Full name (English name)", or just the full name when they match. */
export function personName(person: Pick<TimesheetPersonRef, 'full_name' | 'english_name'> | null | undefined): string {
  if (!person)
    return '—'
  const english = person.english_name?.trim()

  return english && english.toLowerCase() !== person.full_name.trim().toLowerCase()
    ? `${person.full_name} (${english})`
    : person.full_name
}

export function personOption(person: TimesheetPersonRef) {
  return { title: `${personName(person)} · ${person.code}`, value: person.id }
}

/** Who else filled in, edited or submitted the line. */
export function onBehalfLabels(entry: TimesheetEntry): string[] {
  const entered = enteredOnBehalfBy(entry)

  return [
    entered ? `Entered by ${entered}` : '',
    entry.edited_by_name ? `Edited by ${entry.edited_by_name}` : '',
    entry.submitted_by_name ? `Submitted by ${entry.submitted_by_name}` : '',
  ].filter(Boolean)
}

const hongKong = new Intl.DateTimeFormat('en-CA', {
  timeZone: 'Asia/Hong_Kong',
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
  hour: '2-digit',
  minute: '2-digit',
  hourCycle: 'h23',
})

function hongKongParts(value: string): Record<string, string> {
  // Timestamps without an offset are UTC.
  const instant = new Date(/(?:Z|[+-]\d\d:?\d\d)$/i.test(value) ? value : `${value}Z`)

  return Object.fromEntries(hongKong.formatToParts(instant).map(p => [p.type, p.value]))
}

/** Calendar date in Hong Kong. */
export function dateOnly(value: string | null): string {
  if (!value)
    return '—'
  const p = hongKongParts(value)

  return `${p.year}-${p.month}-${p.day}`
}

export function dateTimeLabel(value: string): string {
  const p = hongKongParts(value)

  return `${p.year}-${p.month}-${p.day} ${p.hour}:${p.minute}`
}

export function approverNames(entry: TimesheetEntry): string {
  const people = entry.approvers?.length ? entry.approvers : entry.approver ? [entry.approver] : []

  return people.map(personName).join(' / ') || 'Admin'
}

/** Reviewer once approved; otherwise the assigned approvers, still pending. */
export function approvedByLabel(entry: TimesheetEntry): string {
  if (entry.status === 'approved')
    return entry.reviewed_by_name || entry.reviewed_by?.full_name || entry.reviewed_by?.username || '—'
  if (entry.status === 'draft')
    return '—'

  return `${approverNames(entry)} (pending)`
}

export function hrStatusColor(entry: TimesheetEntry): string | undefined {
  const key = entry.hr_status?.system_key

  return key === 'verified' ? 'success' : key === 'queried' ? 'warning' : undefined
}

export function hrStatusLabel(entry: TimesheetEntry): string {
  return entry.hr_status?.label ?? (entry.status === 'approved' ? 'Pending' : '—')
}

export function apiStatus(error: unknown): number | undefined {
  return error && typeof error === 'object' && 'statusCode' in error
    ? (error as { statusCode?: number }).statusCode
    : undefined
}

export function hrReviewLabel(entry: TimesheetEntry): string {
  return entry.hr_reviewed_at ? `${entry.hr_reviewed_by_name ?? ''} · ${dateOnly(entry.hr_reviewed_at)}` : ''
}

/** Pass only after approval and HR verification, and only when there is no AFRC alert. */
export function timesheetCompliance(entry: TimesheetEntry): 'pass' | 'pending' | 'alerts' {
  if (entry.alerts.length)
    return 'alerts'
  if (entry.status === 'approved' && entry.hr_status?.system_key === 'verified')
    return 'pass'

  return 'pending'
}

const EVENT_LABELS: Record<string, string> = {
  created: 'Added',
  edited: 'Edited',
  deleted: 'Deleted',
  submitted: 'Submitted',
  resubmitted: 'Resubmitted',
  approved: 'Approved',
  queried: 'Queried',
  reopened: 'Reopened',
  hr_verified: 'HR verified',
  hr_queried: 'HR queried',
  hr_pending: 'HR verification undone',
}

export function timesheetEventLabel(action: string): string {
  return EVENT_LABELS[action] ?? action
}

export function timesheetWorkLabel(entry: TimesheetEntry): string {
  if (entry.job)
    return `${entry.job.code} · ${entry.job.client?.full_name ?? ''}`

  return entry.activity ? `${entry.activity.code} · ${entry.activity.label}` : '—'
}
