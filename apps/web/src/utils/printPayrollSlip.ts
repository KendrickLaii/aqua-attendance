import { type PayrollCommissionDetail, type PayrollRecord, getPayrollCommissionDetail } from '@/api/attendance/payroll'
import { DEFAULT_INVOICE_CURRENCY, formatInvoiceMoney } from '@/utils/invoiceDisplay'
import {
  formatPayrollChequeNumber,
  formatPayrollCurrency,
  formatPayrollDashAmount,
  formatPayrollHours,
  safePayrollNumber,
} from '@/utils/payrollDisplay'

const COMPANY_NAME = 'WEALTH IMPACT ENTERPRISE LIMITED'

function escapeHtml(value: string) {
  return value
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
}

function formatSlipDate(iso?: string | null) {
  const date = iso ? new Date(iso) : new Date()
  if (Number.isNaN(date.getTime()))
    return new Date().toLocaleDateString('en-US', { month: 'long', day: 'numeric', year: 'numeric' })

  return date.toLocaleDateString('en-US', { month: 'long', day: 'numeric', year: 'numeric' })
}

function formatPeriodLabel(isoDate: string) {
  const date = new Date(`${isoDate}T00:00:00`)
  if (Number.isNaN(date.getTime()))
    return isoDate

  return date.toLocaleDateString('en-US', { month: 'long', year: 'numeric' })
}

/** Call synchronously from a click handler before any await. */
export function openPayrollSlipPrintPlaceholder(): Window {
  const printWindow = window.open('about:blank', '_blank')
  if (!printWindow)
    throw new Error('Pop-up blocked. Allow pop-ups to print the payroll slip.')

  printWindow.document.open()
  printWindow.document.write(`<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Payroll Slip</title></head>
<body style="font-family:Times New Roman,Times,serif;padding:24px;color:#333">
  <p>Preparing payroll slip…</p>
</body></html>`)
  printWindow.document.close()

  return printWindow
}

function invoiceLineAmount(total: number, currency: string) {
  return currency && currency !== DEFAULT_INVOICE_CURRENCY
    ? formatInvoiceMoney(total, currency)
    : formatPayrollCurrency(total)
}

function metricCell(label: string, value: string, notes: string[]) {
  const subs = notes.map(note => `<div class="metric-sub">${escapeHtml(note)}</div>`).join('')

  return `<div class="metric">
    <div class="metric-label">${escapeHtml(label)}</div>
    <div class="metric-value">${escapeHtml(value)}</div>
    ${subs}
  </div>`
}

/** Page 2. `null` means the detail request failed. */
function commissionSummaryHtml(
  record: PayrollRecord,
  name: string,
  periodLabel: string,
  commission: PayrollCommissionDetail | null,
) {
  const rate = commission?.rate ?? record.commission_rate_snapshot
  const adj1Remark = (record.adjustment_1_remark || '').trim() || '—'
  const adj2Remark = (record.adjustment_2_remark || '').trim() || '—'

  const metrics = [
    metricCell('Base', formatPayrollCurrency(record.base_salary), [
      `OT ${formatPayrollCurrency(record.overtime_pay)} · Holiday ${formatPayrollCurrency(record.holiday_pay)}`,
    ]),
    metricCell('Commission', formatPayrollCurrency(record.commission_pay), [
      rate != null ? `Rate ${rate}%` : '—',
    ]),
    metricCell('Adjustment 1', formatPayrollCurrency(record.adjustment_1), [
      adj1Remark,
      'Base + OT + Holiday + Adj1 = Gross',
    ]),
    metricCell('Gross pay', formatPayrollCurrency(record.gross_pay), []),
    metricCell('Adjustment 2', formatPayrollCurrency(record.adjustment_2), [
      adj2Remark,
      'Gross + Adj2 = Net',
    ]),
    metricCell('Net pay', formatPayrollCurrency(record.net_pay), []),
    metricCell('Cheque#', formatPayrollChequeNumber(record.cheque_number), []),
    metricCell('Cheque amount', formatPayrollCurrency(record.cheque_amount), []),
    metricCell('Cash amount', formatPayrollCurrency(record.cash_amount), ['Cheque + Cash']),
  ].join('')

  let detail = '<p class="empty-note">Commission summary could not be loaded.</p>'
  if (commission) {
    const rateLabel = rate ?? record.commission_rate_snapshot
    const rateText = rateLabel == null ? '—' : `${rateLabel}%`

    const otherLines = commission.other_currencies.map(row => `
      <p class="formula">Commission (${escapeHtml(row.currency)}) — ${escapeHtml(formatInvoiceMoney(row.base_total, row.currency))} billed × ${escapeHtml(rateText)} = <strong>${escapeHtml(formatInvoiceMoney(row.amount, row.currency))}</strong> · not included in gross or net pay</p>`).join('')

    const paidRows = commission.paid.map(row => `
      <tr>
        <td>${escapeHtml(row.invoice_no || row.invoice_id)}</td>
        <td>${escapeHtml(row.student_name || '—')}</td>
        <td class="amt">${escapeHtml(invoiceLineAmount(row.total, row.currency))}</td>
        <td>${escapeHtml(`${row.receipt_no || '—'} · ${row.receipt_date}`)}</td>
      </tr>`).join('')

    const creditRows = commission.credit_notes.map(row => `
      <tr>
        <td>${escapeHtml(row.invoice_no || row.invoice_id)}</td>
        <td class="muted">Credit note · ${escapeHtml(row.status)}</td>
        <td class="amt neg">${escapeHtml(invoiceLineAmount(row.total, row.currency))}</td>
        <td>${escapeHtml(row.date)}</td>
      </tr>`).join('')

    const awaitingRows = commission.awaiting_payment.map(row => `
      <tr>
        <td>${escapeHtml(row.invoice_no || row.invoice_id)}</td>
        <td class="muted">${escapeHtml(row.student_name || '—')} · awaiting payment</td>
        <td class="amt muted">${escapeHtml(invoiceLineAmount(row.total, row.currency))}</td>
        <td class="muted">Bill ${escapeHtml(row.bill_month)}</td>
      </tr>`).join('')

    const empty = !commission.paid.length && !commission.credit_notes.length && !commission.awaiting_payment.length
      ? '<p class="empty-note">No commission invoices this month.</p>'
      : ''

    detail = `
      <p class="formula">Commission — ${escapeHtml(formatPayrollCurrency(commission.base_total))} billed × ${escapeHtml(rateText)} = <strong>${escapeHtml(formatPayrollCurrency(commission.amount))}</strong></p>
      ${otherLines}
      <table class="lines">
        <thead>
          <tr>
            <th>Invoice</th>
            <th>Student</th>
            <th class="amt">Amount</th>
            <th>Reference</th>
          </tr>
        </thead>
        <tbody>${paidRows}${creditRows}${awaitingRows}</tbody>
      </table>
      ${empty}`
  }

  return `
  <section class="summary-page">
    <div class="summary-head">
      <div>
        <div class="summary-name">${escapeHtml(name)}</div>
        <div class="summary-period">${escapeHtml(periodLabel)} · ${escapeHtml(record.payroll_period_start)} – ${escapeHtml(record.payroll_period_end)}</div>
      </div>
      <div class="chips">
        <span class="chip chip-status">${escapeHtml(record.status)}</span>
        <span class="chip chip-regular">${escapeHtml(formatPayrollHours(record.total_regular_hours))} regular</span>
        <span class="chip chip-ot">${escapeHtml(formatPayrollHours(record.total_overtime_hours))} OT</span>
        <span class="chip chip-net">Net ${escapeHtml(formatPayrollCurrency(record.net_pay))}</span>
      </div>
    </div>
    <div class="metrics">${metrics}</div>
    ${detail}
  </section>`
}

export function renderPayrollSlipPrintWindow(
  printWindow: Window,
  record: PayrollRecord,
  commission?: PayrollCommissionDetail | null,
) {
  const name = record.unit_name || record.unit_code || record.unit_id
  const periodLabel = formatPeriodLabel(record.payroll_period_start)
  const slipDate = formatSlipDate(record.payment_date)
  const salary = safePayrollNumber(record.gross_pay)
  const adjustment2 = safePayrollNumber(record.adjustment_2)
  const adjustment2Label = (record.adjustment_2_remark || '').trim() || 'Adjustment 2'

  const adjustment2Amount = adjustment2 < 0
    ? `(${formatPayrollCurrency(Math.abs(adjustment2))})`
    : formatPayrollCurrency(adjustment2)

  const subtotal = safePayrollNumber(record.net_pay)

  const otherCommissionRows = (record.commission_other ?? []).map(row => `
      <tr>
        <td colspan="2" class="indent">${escapeHtml(`Commission (${row.currency}) — not included above`)}</td>
        <td class="amt">${escapeHtml(formatInvoiceMoney(safePayrollNumber(row.amount), row.currency))}</td>
      </tr>`).join('')

  const chequeNumber = (record.cheque_number || '').trim()
  const chequeAmount = safePayrollNumber(record.cheque_amount)
  const cashAmount = safePayrollNumber(record.cash_amount)

  const summaryPage = record.commission_rate_snapshot != null
    ? commissionSummaryHtml(record, name, periodLabel, commission ?? null)
    : ''

  const html = `<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8" />
  <title>Payroll Slip — ${escapeHtml(name)}</title>
  <style>
    * { box-sizing: border-box; }
    body {
      font-family: "Times New Roman", Times, serif;
      margin: 0;
      padding: 36px 48px;
      color: #111;
    }
    .company,
    .title {
      text-align: center;
      font-size: 18px;
      font-weight: 700;
      line-height: 1.3;
      margin: 0;
    }
    .company {
      letter-spacing: 0.04em;
      margin-bottom: 10px;
    }
    .title {
      text-decoration: underline;
      margin-bottom: 28px;
    }
    .meta {
      margin: 0 0 18px;
      font-size: 14px;
      line-height: 1.7;
    }
    .meta .label {
      display: inline-block;
      min-width: 9.5em;
    }
    table {
      width: 100%;
      border-collapse: collapse;
      table-layout: fixed;
      font-size: 14px;
    }
    th, td {
      padding: 6px 4px;
      vertical-align: bottom;
    }
    th {
      border-bottom: 1px solid #111;
      font-weight: 700;
      text-align: left;
    }
    .pay-col {
      width: 11.5em;
    }
    th.amt, td.amt {
      text-align: right;
      white-space: nowrap;
      width: 22%;
    }
    .indent { padding-left: 1.5em; }
    .subtotal td.amt {
      border-bottom: 1px solid #111;
    }
    .split-cell {
      text-align: left;
      white-space: nowrap;
    }
    .split-label {
      display: inline-block;
      width: 4.6em;
    }
    .split-blank {
      display: inline-block;
      min-width: 5.5em;
      border-bottom: 1px solid #111;
      padding: 0 2px;
    }
    .cash-amt {
      border-bottom: 1px solid #111;
    }
    .grand td.amt {
      border-bottom: 3px double #111;
      font-weight: 700;
      padding-top: 8px;
    }
    .signoff {
      width: 100%;
      border-collapse: collapse;
      margin-top: 56px;
      font-size: 14px;
    }
    .signoff td {
      padding: 0;
      vertical-align: bottom;
    }
    .signoff tr + tr td {
      padding-top: 22px;
    }
    .sign-label {
      white-space: nowrap;
      width: 1%;
      padding-right: 10px !important;
    }
    .sign-blank {
      border-bottom: 1px solid #111;
      height: 1.5em;
      width: 38%;
      padding: 0 6px !important;
    }
    .sign-gap {
      width: 8%;
    }
    .summary-page {
      page-break-before: always;
      break-before: page;
      font-family: "Segoe UI", "Noto Sans TC", "Microsoft JhengHei", sans-serif;
    }
    .summary-head {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 16px;
      margin-bottom: 14px;
    }
    .summary-name {
      font-size: 16px;
      font-weight: 600;
    }
    .summary-period {
      margin-top: 2px;
      font-size: 12px;
      color: #666;
    }
    .chips {
      display: flex;
      flex-wrap: wrap;
      justify-content: flex-end;
      gap: 6px;
    }
    .chip {
      border: 1px solid #c5c5c5;
      border-radius: 4px;
      padding: 2px 8px;
      font-size: 12px;
      line-height: 1.5;
      white-space: nowrap;
    }
    .chip-status { color: #3949ab; border-color: #9fa8da; background: #e8eaf6; }
    .chip-regular { color: #2e7d32; border-color: #a5d6a7; background: #e8f5e9; }
    .chip-ot { color: #1565c0; border-color: #90caf9; background: #e3f2fd; }
    .chip-net { color: #1b5e20; border-color: #66bb6a; background: #e8f5e9; font-weight: 600; }
    .metrics {
      display: grid;
      grid-template-columns: repeat(5, minmax(0, 1fr));
      gap: 10px 12px;
      margin-bottom: 12px;
    }
    .metric { min-width: 0; }
    .metric-label { color: #666; font-size: 11px; }
    .metric-value { font-size: 14px; font-weight: 700; margin-top: 2px; overflow-wrap: anywhere; }
    .metric-sub { color: #666; font-size: 11px; margin-top: 4px; }
    .formula {
      font-size: 12px;
      color: #555;
      margin: 0 0 8px;
    }
    table.lines {
      width: 100%;
      font-size: 13px;
    }
    table.lines th {
      border-bottom: 1px solid #ccc;
      font-size: 11px;
      color: #666;
      font-weight: 600;
    }
    table.lines td { padding: 5px 4px; border-bottom: 1px solid #eee; }
    table.lines .muted { color: #666; }
    table.lines .neg { color: #c62828; }
    .empty-note { color: #666; font-size: 13px; margin-top: 8px; }
    @media print {
      body { padding: 12mm 16mm; }
      .summary-page { page-break-before: always; break-before: page; }
      table.lines tr { break-inside: avoid; page-break-inside: avoid; }
    }
  </style>
</head>
<body>
  <p class="company">${escapeHtml(COMPANY_NAME)}</p>
  <p class="title">PAYROLL SLIP</p>
  <div class="meta">
    <div><span class="label">Date</span>: ${escapeHtml(slipDate)}</div>
    <div><span class="label">Name</span>: ${escapeHtml(name)}</div>
    <div><span class="label">Payroll period</span>: ${escapeHtml(periodLabel)}</div>
  </div>
  <table>
    <col>
    <col class="pay-col">
    <col class="amt">
    <thead>
      <tr>
        <th colspan="2">Description</th>
        <th class="amt">Amount (HK$)</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td colspan="2">Salary for ${escapeHtml(periodLabel)}</td>
        <td class="amt">${escapeHtml(formatPayrollCurrency(salary))}</td>
      </tr>
      <tr>
        <td colspan="2" class="indent">${escapeHtml(adjustment2Label)}</td>
        <td class="amt">${escapeHtml(adjustment2Amount)}</td>
      </tr>
      <tr class="subtotal">
        <td colspan="2"></td>
        <td class="amt">${escapeHtml(formatPayrollCurrency(subtotal))}</td>
      </tr>
      <tr>
        <td></td>
        <td class="split-cell">
          <span class="split-label">Cheque#</span><span class="split-blank">${escapeHtml(chequeNumber)}</span>
        </td>
        <td class="amt">${escapeHtml(formatPayrollDashAmount(chequeAmount))}</td>
      </tr>
      <tr>
        <td></td>
        <td class="split-cell">
          <span class="split-label">Cash</span>
        </td>
        <td class="amt cash-amt">${escapeHtml(formatPayrollDashAmount(cashAmount))}</td>
      </tr>
      <tr class="grand">
        <td colspan="2"></td>
        <td class="amt">${escapeHtml(formatPayrollCurrency(subtotal))}</td>
      </tr>${otherCommissionRows}
    </tbody>
  </table>
  <table class="signoff">
    <tr>
      <td class="sign-label">Approved by :</td>
      <td class="sign-blank"></td>
      <td class="sign-gap"></td>
      <td class="sign-label">Received by :</td>
      <td class="sign-blank"></td>
    </tr>
    <tr>
      <td class="sign-label">Date :</td>
      <td class="sign-blank"></td>
      <td class="sign-gap"></td>
      <td class="sign-label">Date :</td>
      <td class="sign-blank"></td>
    </tr>
  </table>
  ${summaryPage}
</body>
</html>`

  printWindow.document.open()
  printWindow.document.write(html)
  printWindow.document.close()
}

export async function printPayrollSlip(printWindow: Window, record: PayrollRecord) {
  let commission: PayrollCommissionDetail | null | undefined
  if (record.commission_rate_snapshot != null) {
    try {
      commission = await getPayrollCommissionDetail(record.id)
    }
    catch {
      commission = null
    }
  }

  if (printWindow.closed)
    return

  renderPayrollSlipPrintWindow(printWindow, record, commission)
  printWindow.focus()
  printWindow.print()
}
