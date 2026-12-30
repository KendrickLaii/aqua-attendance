import assert from 'node:assert/strict'
import { describe, it } from 'node:test'
import type { TuitionInvoice, TuitionInvoiceLine } from '../api/attendance/tuitionInvoices'
import {
  billingLabel,
  buildInvoiceListCsv,
  classPreview,
  creditLinesFromInvoice,
  creditNoteUsesNegativePrice,
  defaultCreditFee,
  defaultCreditQty,
  filterChargeInvoices,
  filterCreditNoteInvoices,
  filterTuitionInvoices,
  formatInvoiceMoney,
  formatInvoiceQty,
  formatMoneyByCurrency,
  invoiceLineFormula,
  invoiceLinesEditable,
  invoiceListDate,
  invoiceOpenedBy,
  invoicePeriodLabel,
  invoicePeriodMonthLabel,
  invoiceReceiptLabel,
  invoiceStatusTotals,
  invoiceStudentLabel,
  isChargeInvoice,
  isCreditInvoice,
  mergeCurrencyTotals,
  monthLabelToPeriod,
  normalizeCreditNoteLine,
  periodFromMonthLabels,
  setAccountingNegatives,
} from './invoiceDisplay'

function line(over: Partial<TuitionInvoiceLine> = {}): TuitionInvoiceLine {
  return {
    id: 'line-1',
    invoice_id: 'inv-1',
    enrollment_id: null,
    sku_id: null,
    sku_code: 'MATH-P3',
    name_zh: '小三数学',
    billing_unit: 'monthly',
    unit_price: 800,
    quantity: 1,
    amount: 800,
    month_label: 'Sept-26',
    staff_name: 'Ada',
    created_at: '',
    ...over,
  }
}

function invoice(over: Partial<TuitionInvoice> = {}): TuitionInvoice {
  return {
    id: 'inv-1',
    unit_id: 'u-1',
    unit_name: 'Chan Tai Man',
    unit_code: 'S001',
    manual_student_name: null,
    staff_name: 'Ada',
    tutor_unit_id: null,
    payable_to_name: null,
    payee_name: null,
    location_id: 'loc-1',
    period_start: '2026-09-01',
    period_end: '2026-09-30',
    issue_date: null,
    status: 'draft',
    kind: 'tuition',
    total: 800,
    currency: 'HKD',
    top_notes: null,
    notes: 'remark',
    invoice_no: 'INV-1',
    receipt_no: null,
    issued_at: null,
    lines: [line()],
    created_at: '',
    updated_at: '',
    ...over,
  }
}

describe('invoiceDisplay', () => {
  it('formats Hong Kong dollar amounts', () => {
    assert.equal(formatInvoiceMoney(800), 'HK$800.00')
    assert.equal(formatInvoiceMoney(-200), '-HK$200.00')
    setAccountingNegatives(true)
    assert.equal(formatInvoiceMoney(-200), '(HK$200.00)')
    setAccountingNegatives(false)
  })

  it('formats other currencies and totals by currency', () => {
    assert.equal(formatInvoiceMoney(500, 'USD'), 'US$500.00')
    assert.equal(formatInvoiceMoney(-20, 'JPY'), '-JP¥20.00')
    assert.equal(formatMoneyByCurrency({}), 'HK$0.00')
    assert.equal(
      formatMoneyByCurrency({ USD: 500, HKD: 9000 }),
      'HK$9,000.00 · US$500.00',
    )
  })

  it('treats negative totals as credit notes and unpaid bills as editable', () => {
    assert.equal(isCreditInvoice(invoice({ total: -200 })), true)
    assert.equal(isCreditInvoice(invoice({ total: 800 })), false)
    assert.equal(invoiceLinesEditable('draft'), true)
    assert.equal(invoiceLinesEditable('issued'), true)
    assert.equal(invoiceLinesEditable('paid'), false)
    assert.equal(invoiceLinesEditable('void'), false)
  })

  it('builds credit-note lines with the opposite quantity', () => {
    assert.deepEqual(creditLinesFromInvoice(invoice({
      lines: [line({ month_label: 'Sept-26', name_zh: '私補', unit_price: 200, quantity: 1 })],
    })), [{ month: 'Sept-26', course: '私補', fee: 200, qty: -1 }])
    assert.deepEqual(creditLinesFromInvoice(invoice({
      lines: [line({ month_label: 'Dec-26', name_zh: 'Disbursements', unit_price: 0, quantity: 0 })],
    })), [{ month: 'Dec-26', course: 'Disbursements', fee: 0, qty: 0 }])
  })

  it('defaults a class fee to a positive amount and quantity to -1', () => {
    assert.equal(defaultCreditFee(1785), '1785')
    assert.equal(defaultCreditFee(-1785), '1785')
    assert.equal(defaultCreditFee(null), '')
    assert.equal(defaultCreditQty(), '-1')
  })

  it('keeps old credit notes on a negative price and saves new ones with a negative quantity', () => {
    assert.equal(creditNoteUsesNegativePrice(invoice({
      total: -200,
      lines: [line({ unit_price: -200, quantity: 1, amount: -200 })],
    })), true)
    assert.equal(creditNoteUsesNegativePrice(invoice({
      total: -200,
      lines: [line({ unit_price: 200, quantity: -1, amount: -200 })],
    })), false)
    assert.deepEqual(normalizeCreditNoteLine(200, 1, false), { fee: 200, qty: -1 })
    assert.deepEqual(normalizeCreditNoteLine(-200, 1, false), { fee: 200, qty: -1 })
    assert.deepEqual(normalizeCreditNoteLine(0, 0, false), { fee: 0, qty: 0 })
    assert.deepEqual(normalizeCreditNoteLine(-200, 1, true), { fee: -200, qty: 1 })
    assert.deepEqual(normalizeCreditNoteLine(200, 1, true), { fee: -200, qty: 1 })
  })

  it('splits charge invoices from credit notes', () => {
    const charge = invoice({ id: 'inv-1', total: 800 })
    const credit = invoice({ id: 'cn-1', total: -1785 })
    const rows = [charge, credit]

    assert.equal(isChargeInvoice(charge), true)
    assert.equal(isChargeInvoice(credit), false)
    assert.deepEqual(filterChargeInvoices(rows, { status: 'all', query: '' }).map(row => row.id), ['inv-1'])
    assert.deepEqual(filterCreditNoteInvoices(rows, { status: 'all', query: '' }).map(row => row.id), ['cn-1'])
  })

  it('labels billing units in staff English', () => {
    assert.equal(billingLabel('per_session'), 'Per class')
    assert.equal(billingLabel('manual'), 'Manual')
    assert.equal(billingLabel('monthly'), 'Monthly')
  })

  it('labels per-session billing as One-off for CPA', () => {
    assert.equal(billingLabel('per_session', true), 'One-off')
    assert.equal(billingLabel('yearly', true), 'Yearly')
    assert.equal(billingLabel('monthly', true), 'Monthly')
    assert.equal(billingLabel('manual', true), 'Manual')
  })

  it('formats line quantities by billing unit', () => {
    assert.equal(formatInvoiceQty(line({ billing_unit: 'per_session', quantity: 1 })), '1 session')
    assert.equal(formatInvoiceQty(line({ billing_unit: 'per_session', quantity: 8 })), '8 sessions')
    assert.equal(formatInvoiceQty(line({ billing_unit: 'manual', quantity: 1 })), '1')
    assert.equal(formatInvoiceQty(line({ billing_unit: 'monthly', quantity: 1 })), '1 month')
    assert.equal(formatInvoiceQty(line({ billing_unit: 'monthly', quantity: 2 })), '2 months')
  })

  it('shows qty × price for a line formula', () => {
    assert.equal(invoiceLineFormula(line()), '1 month × HK$800.00')
  })

  it('previews one or more class names', () => {
    assert.equal(classPreview(invoice({ lines: [] })), 'No lines')
    assert.equal(classPreview(invoice()), '小三数学')
    assert.equal(classPreview(invoice({
      lines: [line(), line({ id: 'line-2', name_zh: '英文' })],
    })), '小三数学 +1')
  })

  it('labels the billed period and who opened the bill', () => {
    assert.equal(invoicePeriodLabel(invoice()), '2026-09-01 – 2026-09-30')
    assert.equal(invoicePeriodLabel(invoice({ period_end: '2026-09-01' })), '2026-09-01')
    assert.equal(invoiceOpenedBy(invoice()), 'Ada')
    assert.equal(invoiceOpenedBy(invoice({ staff_name: '  ' })), '')
  })

  it('labels the billed period as month and year', () => {
    assert.equal(invoicePeriodMonthLabel(invoice({ period_start: '2026-12-01', period_end: '2026-12-31' })), '12/2026')
    assert.equal(invoicePeriodMonthLabel(invoice({ period_end: '2026-09-01' })), '09/2026')
    assert.equal(invoicePeriodMonthLabel(invoice({ period_end: '2027-01-31' })), '09/2026 – 01/2027')
  })

  it('labels the receipt with the bill status', () => {
    assert.equal(invoiceReceiptLabel(invoice({ status: 'paid', receipt_no: 'R261217' })), 'Paid, Receipt no. R261217')
    assert.equal(invoiceReceiptLabel(invoice()), '')
  })

  it('reads line month labels as a billing period', () => {
    assert.equal(monthLabelToPeriod('Oct-26'), '2026-10')
    assert.equal(monthLabelToPeriod('Sept-26'), '2026-09')
    assert.equal(monthLabelToPeriod('2026-6'), '2026-06')
    assert.equal(monthLabelToPeriod('6,13,20/ Oct'), '')
    assert.equal(monthLabelToPeriod(''), '')
    assert.equal(periodFromMonthLabels(['Sept-26', 'Oct-26', '']), '2026-10')
    assert.equal(periodFromMonthLabels(['', 'n/a']), '')
  })

  it('prefers enrolled student name, then walk-in name', () => {
    assert.equal(invoiceStudentLabel(invoice()), 'Chan Tai Man')
    assert.equal(invoiceStudentLabel(invoice({ unit_name: null, manual_student_name: 'Walk-in' })), 'Walk-in')
    assert.equal(invoiceStudentLabel(invoice({ unit_name: null, manual_student_name: null })), '—')
  })

  it('filters invoices by status and student / class / invoice no.', () => {
    const rows = [
      invoice(),
      invoice({
        id: 'inv-2',
        status: 'issued',
        unit_name: 'Wong Mei',
        invoice_no: 'INV-2',
        lines: [line({ name_zh: '英文', sku_code: 'ENG' })],
      }),
    ]

    assert.equal(filterTuitionInvoices(rows, { status: 'issued', query: '' }).length, 1)
    assert.equal(filterTuitionInvoices(rows, { status: 'all', query: 'wong' })[0].id, 'inv-2')
    assert.equal(filterTuitionInvoices(rows, { status: 'all', query: 'INV-1' })[0].id, 'inv-1')
    assert.equal(filterTuitionInvoices(rows, { status: 'all', query: '英文' })[0].id, 'inv-2')
    assert.equal(filterTuitionInvoices(rows, { status: 'paid', query: '' }).length, 0)
  })

  it('filters by client id and keeps walk-in bills out of a client filter', () => {
    const rows = [
      invoice(),
      invoice({ id: 'inv-2', unit_id: 'u-2', unit_code: 'CAS001', unit_name: 'Other' }),
      invoice({ id: 'inv-3', unit_id: null, unit_code: null, unit_name: null, manual_student_name: 'Walk-in' }),
    ]

    assert.deepEqual(
      filterTuitionInvoices(rows, { status: 'all', query: '', unitId: 'u-2' }).map(row => row.id),
      ['inv-2'],
    )
  })

  it('keeps draft and issued bills when collecting, then follows a status chip', () => {
    const rows = [
      invoice({ id: 'd', status: 'draft', total: 100 }),
      invoice({ id: 'i', status: 'issued', total: 200 }),
      invoice({ id: 'p', status: 'paid', total: 300 }),
    ]

    const searched = filterTuitionInvoices(rows, { status: 'all', query: '' })

    const collecting = filterTuitionInvoices(rows, { status: 'all', query: '', collectibleOnly: true })

    const paid = filterTuitionInvoices(rows, { status: 'paid', query: '' })

    assert.equal(searched.length, 3)
    assert.deepEqual(collecting.map(row => row.id), ['d', 'i'])
    assert.equal(invoiceStatusTotals(collecting).draft.count, 1)
    assert.equal(mergeCurrencyTotals(invoiceStatusTotals(paid).paid.amount).HKD, 300)
    assert.equal(invoiceStatusTotals(paid).issued.count, 0)
  })

  it('uses the printed date and exports the current rows as CSV', () => {
    assert.equal(invoiceListDate(invoice()), '2026-09-01')
    assert.equal(invoiceListDate(invoice({ issue_date: '2026-09-15' })), '2026-09-15')

    const csv = buildInvoiceListCsv(
      [invoice({ unit_name: 'Chan, Tai Man', source_invoice_no: 'INV-9' })],
      { credit: true, locationName: () => 'DRJ' },
    )

    assert.ok(csv.startsWith('\uFEFFDate,Client code,Client,Invoice no.,Team,Status,Currency,Amount,Staff,Original invoice'))
    assert.match(csv, /"Chan, Tai Man"/)
    assert.match(csv, /INV-9/)
  })
})
