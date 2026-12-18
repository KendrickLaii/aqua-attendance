import { $attendanceApi } from '@/utils/attendanceApi'
import { type AttendanceListResult, fetchAllAttendancePages, fetchAttendanceListWithTotal } from '@/utils/attendanceListApi'

export type TuitionInvoiceStatus = 'draft' | 'issued' | 'paid' | 'void'

export interface TuitionInvoiceLine {
  id: string
  invoice_id: string
  enrollment_id: string | null
  sku_id: string | null
  sku_code: string
  name_zh: string
  billing_unit: string
  unit_price: number
  quantity: number
  amount: number
  month_label: string | null
  staff_name: string | null
  purchase_id?: string | null
  created_at: string
}

export type TuitionInvoiceKind = 'tuition' | 'manual'

export interface TuitionInvoice {
  id: string
  unit_id: string | null
  unit_name: string | null
  unit_code: string | null
  manual_student_name: string | null
  staff_name: string | null

  /** Staff unit the Tutor name resolves to — commission matches this id, not the name. */
  tutor_unit_id: string | null
  payable_to_name: string | null
  payee_name: string | null
  location_id: string
  period_start: string
  period_end: string

  /** Date typed on a manual invoice / credit note; billing month is period_start–period_end. */
  issue_date: string | null

  /** ABC annual-return deadline. Blank hides the reminder. Not the issue date. */
  annual_return_deadline?: string | null
  status: TuitionInvoiceStatus
  kind: TuitionInvoiceKind
  total: number
  currency: string
  top_notes: string | null
  notes: string | null
  invoice_no: string | null
  receipt_no?: string | null
  source_invoice_id?: string | null
  source_invoice_no?: string | null
  linked_credit_notes?: { id: string; invoice_no: string | null }[]
  issued_at: string | null
  lines: TuitionInvoiceLine[]
  created_at: string
  updated_at: string
}

export interface LeftoverPurchase {
  unit_code: string | null
  unit_name: string | null
  sku_code: string | null
  purchased_at: string
  purchased_quantity: number
}

export interface GenerateSupplementLine {
  sku_code: string | null
  name_zh: string
  billing_unit: string
  quantity: number
  unit_price: number
  amount: number
}

export interface GenerateSupplement {
  unit_id: string
  unit_code: string | null
  unit_name: string | null
  prior_invoice_nos: string[]
  lines: GenerateSupplementLine[]
  total: number
  is_new?: boolean
}

export interface GenerateCreditNeeded {
  unit_id: string
  unit_code: string | null
  unit_name: string | null
  invoice_no: string | null
  invoice_status: string
  sku_code: string | null
  name_zh: string
  amount: number
  reason: string
}

export interface TuitionInvoiceGenerateResult {
  created: number
  updated: number
  skipped: number
  deleted?: number
  leftover_unbilled?: number
  leftover_purchases?: LeftoverPurchase[]
  supplements?: GenerateSupplement[]
  needs_credit_note?: GenerateCreditNeeded[]
}

export async function listTuitionInvoicesWithTotal(params?: {
  year?: number
  month?: number
  date_from?: string
  date_to?: string
  status?: string
  location_id?: string
  page?: number
  page_size?: number
}): Promise<AttendanceListResult<TuitionInvoice>> {
  return await fetchAttendanceListWithTotal<TuitionInvoice>('/tuition-invoices', params)
}

export async function listAllTuitionInvoices(params: {
  year?: number
  month?: number
  date_from?: string
  date_to?: string
  status?: string
  location_id?: string
} = {}): Promise<AttendanceListResult<TuitionInvoice>> {
  return await fetchAllAttendancePages<TuitionInvoice>('/tuition-invoices', params)
}

export async function generateTuitionInvoices(
  year: number,
  month: number,
  locationId?: string | null,
): Promise<TuitionInvoiceGenerateResult> {
  const params = new URLSearchParams()

  params.set('year', String(year))
  params.set('month', String(month))
  if (locationId)
    params.set('location_id', locationId)

  return await $attendanceApi(`/tuition-invoices/generate?${params.toString()}`, { method: 'POST' })
}

export async function getNextInvoiceNo(
  locationId: string,
  series: 'invoice' | 'credit' = 'invoice',
): Promise<string> {
  const result = await $attendanceApi<{ next_no: number; invoice_no?: string }>(
    `/tuition-invoices/next-no?location_id=${locationId}&series=${series}`,
  )

  return result.invoice_no ?? String(result.next_no)
}

export async function allocateInvoiceNo(locationId: string): Promise<number> {
  const result = await $attendanceApi<{ next_no: number }>(
    `/tuition-invoices/allocate-no?location_id=${locationId}`,
    { method: 'POST' },
  )

  return result.next_no
}

export interface ManualInvoiceLine {
  month: string
  course: string
  fee: number
  qty: number
  staff_name?: string | null

  /** Existing line to keep enrollment / SKU identity when editing. */
  id?: string

  /** Set to settle an unbilled per-session purchase; qty comes from the purchase. */
  purchase_id?: string
}

export interface ManualInvoicePayload {
  date: string

  /** Billing month "YYYY-MM". Ignored for credit notes (they stay on `date`). */
  period?: string
  location_id: string
  unit_id?: string | null
  manual_student_name?: string | null

  /** Invoice-level 開單人 — who issued it, for commission records. */
  staff_name?: string | null

  /** Selected staff unit; the server overwrites staff_name with its full_name. */
  tutor_unit_id?: string | null
  payable_to_name?: string | null
  payee_name?: string | null
  invoice_no?: string | null
  currency?: string
  top_notes?: string | null
  notes?: string | null
  annual_return_deadline?: string | null
  source_invoice_id?: string | null
  lines: ManualInvoiceLine[]
}

export async function createManualTuitionInvoice(payload: ManualInvoicePayload): Promise<TuitionInvoice> {
  return await $attendanceApi('/tuition-invoices/manual', { method: 'POST', body: payload })
}

export async function updateTuitionInvoice(
  invoiceId: string,
  payload: {
    status?: TuitionInvoiceStatus
    currency?: string
    top_notes?: string | null
    notes?: string | null
    invoice_no?: string | null
    staff_name?: string | null
    tutor_unit_id?: string | null
    payable_to_name?: string | null
    payee_name?: string | null
    period?: string
    date?: string
    annual_return_deadline?: string | null
    lines?: ManualInvoiceLine[]
  },
): Promise<TuitionInvoice> {
  return await $attendanceApi(`/tuition-invoices/${invoiceId}`, { method: 'PATCH', body: payload })
}

export async function deleteTuitionInvoice(invoiceId: string): Promise<void> {
  await $attendanceApi(`/tuition-invoices/${invoiceId}`, { method: 'DELETE' })
}
