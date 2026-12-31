import { formatAccountingNumber, invoiceCurrencySymbol } from '@/utils/invoiceDisplay'
import type { TuitionInvoicePrintData, TuitionInvoicePrintLine } from '@/utils/printTuitionInvoice'

/** Round mark and the supplied letterhead artwork, inlined before print. */
export const DRJ_DEBIT_NOTE_LOGO = '/brands/drj-logo.png'

export const DRJ_DEBIT_NOTE_LETTERHEAD = '/brands/drj-letterhead.png'

/** Combined mark and company name from the E.CPA debit note. */
export const ECPA_DEBIT_NOTE_LOGO = '/brands/ecpa-logo.png'

export interface DebitNoteRemittanceLine {
  label: string
  value: string
}

export interface DebitNoteTeamCopy {
  paymentText: string
  letterheadName: string
  letterheadAddress: string
  letterheadContact: string
  dueText: string
  remittance: DebitNoteRemittanceLine[]
  signatory: string
}

const ABC_DUE = 'This debit note is due on presents.'

/** Optional Remark 1 text. Printed above the fee lines. */
export const ABC_PROFESSIONAL_FEE_REMARK = 'Being professional fee for the following:'

/** Optional Remark 2 text. The user types the date in place of the blank. */
export const ABC_ANNUAL_RETURN_REMARK = '* Please be reminded that to settle the payment on or before ________, late filing of Annual Return will cause additional government filing fee. The service fee does not include the late additional filing fee.'

const ABC_REMITTANCE: { label: string; key: string }[] = [
  { label: 'Beneficiary', key: 'invoice_beneficiary' },
  { label: 'Account No.', key: 'invoice_account_no' },
  { label: 'FPS ID', key: 'invoice_fps_id' },
  { label: 'Bank Name', key: 'invoice_bank_name' },
  { label: 'Branch address', key: 'invoice_branch_address' },
  { label: 'Bank Code', key: 'invoice_bank_code' },
  { label: 'SWIFT Code', key: 'invoice_swift' },
]

function detailString(details: Record<string, unknown>, key: string): string {
  const value = details[key]

  return typeof value === 'string' ? value.trim() : ''
}

export type DebitNoteFirmLayout = 'drj' | 'abc' | 'ecpa'

function compactTeamCode(value: string): string {
  return value.replace(/[^A-Z0-9]/g, '')
}

function teamLabels(location: {
  code?: string | null
  name_en?: string | null
  name_zh?: string | null
}): { code: string; compact: string; name: string } {
  const code = (location.code ?? '').trim().toUpperCase()

  return {
    code,
    compact: compactTeamCode(code),
    name: `${location.name_en ?? ''} ${location.name_zh ?? ''}`.toUpperCase(),
  }
}

function matchesEcpa(location: {
  code?: string | null
  name_en?: string | null
  name_zh?: string | null
}): boolean {
  const labels = teamLabels(location)

  return labels.compact === 'ECPA'
    || /\bE\.?\s*CPA\b/.test(labels.name)
    || labels.name.includes('ETERNITY')
}

function matchesAbc(location: {
  code?: string | null
  name_en?: string | null
  name_zh?: string | null
}): boolean {
  const labels = teamLabels(location)

  return labels.code === 'ABC' || /\bABC\b/.test(labels.name)
}

function matchesDrj(location: {
  code?: string | null
  name_en?: string | null
  name_zh?: string | null
}): boolean {
  const labels = teamLabels(location)

  return labels.code === 'DRJ' || /\bDRJ\b/.test(labels.name)
}

/** DRJ, ABC, and E.CPA buttons use that firm's Team, not the invoice's Team. */
export function debitNoteFirmLocation<T extends {
  code?: string | null
  name_en?: string | null
  name_zh?: string | null
  details?: Record<string, unknown> | null
}>(locations: T[], layout: DebitNoteFirmLayout): T | undefined {
  if (layout === 'ecpa')
    return locations.find(location => matchesEcpa(location))

  const token = layout === 'abc' ? 'ABC' : 'DRJ'

  const labeled = locations.map(location => ({
    location,
    code: (location.code ?? '').trim().toUpperCase(),
    name: `${location.name_en ?? ''} ${location.name_zh ?? ''}`.toUpperCase(),
  }))

  const byCode = labeled.find(row => row.code === token)

  if (byCode)
    return byCode.location

  const byName = labeled.find(row => new RegExp(`\\b${token}\\b`).test(row.name))

  if (byName)
    return byName.location

  if (layout !== 'abc')
    return undefined

  const withLetterhead = locations.filter(location => {
    const name = location.details?.letterhead_name

    return typeof name === 'string' && name.trim().length > 0
  })

  return withLetterhead.length === 1 ? withLetterhead[0] : undefined
}

/** Print layout follows the invoice Team. Unknown or missing Teams use DRJ. */
export function debitNoteLayoutForLocation(location?: {
  code?: string | null
  name_en?: string | null
  name_zh?: string | null
} | null): DebitNoteFirmLayout {
  if (!location)
    return 'drj'

  if (matchesEcpa(location))
    return 'ecpa'

  if (matchesAbc(location))
    return 'abc'

  if (matchesDrj(location))
    return 'drj'

  return 'drj'
}

/** Use DRJ when the invoice Team's firm cannot be found. */
export function debitNotePrintLayout<T extends {
  code?: string | null
  name_en?: string | null
  name_zh?: string | null
  details?: Record<string, unknown> | null
}>(locations: T[], location?: T | null): DebitNoteFirmLayout {
  const layout = debitNoteLayoutForLocation(location)

  if (layout !== 'drj' && !debitNoteFirmLocation(locations, layout))
    return 'drj'

  return layout
}

export function debitNoteTeamCopy(location: {
  details?: Record<string, unknown> | null
}): DebitNoteTeamCopy {
  const details = location.details ?? {}

  return {
    paymentText: detailString(details, 'bank_invoice') || detailString(details, 'invoice_payment'),
    letterheadName: detailString(details, 'letterhead_name'),
    letterheadAddress: detailString(details, 'letterhead_address'),
    letterheadContact: detailString(details, 'letterhead_contact'),
    dueText: detailString(details, 'invoice_due'),
    remittance: ABC_REMITTANCE
      .map(row => ({ label: row.label, value: detailString(details, row.key) }))
      .filter(row => row.value),
    signatory: detailString(details, 'invoice_signatory') || detailString(details, 'letterhead_name'),
  }
}

/** Letterhead comes from the button's firm. Remittance comes from the bill's Team when given. */
export function debitNotePrintFields(
  team: DebitNoteTeamCopy | null | undefined,
  billTeam?: DebitNoteTeamCopy | null,
): Pick<
  TuitionInvoicePrintData,
  'paymentText' | 'letterheadName' | 'letterheadAddress' | 'letterheadContact' | 'dueText' | 'remittance' | 'signatory'
> {
  if (!team && !billTeam)
    return {}

  const remittance = billTeam?.remittance ?? team?.remittance

  return {
    paymentText: team?.paymentText || undefined,
    letterheadName: team?.letterheadName,
    letterheadAddress: team?.letterheadAddress,
    letterheadContact: team?.letterheadContact,
    dueText: team?.dueText || undefined,
    remittance,
    signatory: team?.signatory,
  }
}

function textBlock(value: string): string {
  return escapeHtml(value).replace(/\n/g, '<br>')
}

/** `**words**` in bank_invoice prints bold. The rest stays plain text. */
function paymentBlock(value: string): string {
  return textBlock(value).replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
}

/** Keep each comma-separated phrase together. Lines may break after a comma. */
function glueAddress(value: string): string {
  return value.split('\n').map(glueAddressLine).join('\n')
}

function glueAddressLine(line: string): string {
  const pieces = line.split(/([,，、])/)

  const glued = pieces.map((piece, index) => {
    if (index % 2 === 1)
      return `${piece} `

    return piece.trim().replace(/[ \t]+/g, '\u00A0')
  }).join('')

  return glued.trim()
}

function escapeHtml(value: string) {
  return value
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
}

function formatMoney(value: number | null): string {
  if (value == null || Number.isNaN(value))
    return ''

  return formatAccountingNumber(Number(value))
}

/** A zero amount stays blank. Filler rows (null) stay empty too. */
function formatMoneyOrDash(value: number | null): string {
  if (value == null || Number.isNaN(value) || Number(value) === 0)
    return ''

  return formatMoney(value)
}

function formatQtyOrDash(value: number | null): string {
  if (value == null || Number.isNaN(value))
    return ''

  if (Number(value) === 0)
    return ''

  return Number(value).toLocaleString('en-US', { maximumFractionDigits: 2 })
}

function detailCells(line: TuitionInvoicePrintLine | null, detailed: boolean, blankZero = false): string {
  if (!detailed)
    return ''

  const hide = blankZero && (line == null || line.amount == null || Number(line.amount) === 0)

  const fee = hide ? null : (line?.fee ?? null)

  const qty = hide ? null : (line?.qty ?? null)

  return `
          <td class="num">${escapeHtml(formatMoneyOrDash(fee))}</td>
          <td class="qty">${escapeHtml(formatQtyOrDash(qty))}</td>`
}

/** Debit notes use D/M/YY, for example 13/11/26. */
function formatDebitDate(date: Date): string {
  if (Number.isNaN(date.getTime()))
    return ''

  const year = String(date.getFullYear()).slice(2)

  return `${date.getDate()}/${date.getMonth() + 1}/${year}`
}

function clientName(data: TuitionInvoicePrintData): string {
  let name = data.studentName.trim()

  const code = data.clientCode?.trim()

  if (code && name.endsWith(`(${code})`))
    name = name.slice(0, -(code.length + 2)).trim()

  return name
}

function billToBlock(data: TuitionInvoicePrintData): string {
  const name = clientName(data)

  const address = (data.billTo ?? '').trim()

  const who = name ? `<div class="who">${escapeHtml(name)}</div>` : ''

  const addr = address ? `<div class="addr">${escapeHtml(glueAddress(address))}</div>` : ''

  return `${who}${addr}`
}

/** Contact person on the client. Printed as Attn on an ABC debit note. */
export function debitNoteAttn(unit: {
  emergency_contact_name?: string | null
}): string {
  return (unit.emergency_contact_name ?? '').trim()
}

/** Keep "27-29" on one line when the address wraps. */
function keepNumberRanges(value: string): string {
  return value.replace(/(\d)-(\d)/g, '$1\u2011$2')
}

/**
 * Bill to, Attn, and the address share one value column, so the person
 * and the address line up with the company name.
 */
function abcBillBlock(data: TuitionInvoicePrintData): string {
  const name = clientName(data)

  const attnLines = (data.attn ?? '').split('\n').map(line => line.trim()).filter(Boolean)

  const address = keepNumberRanges(glueAddress((data.billTo ?? '').trim()))

  const rows = [
    `<div class="k">Bill to:</div><div class="bill-value">${escapeHtml(name)}</div>`,
    `<div class="k">Attn:</div><div class="bill-value">${escapeHtml(attnLines[0] ?? '')}</div>`,
  ]

  for (const line of attnLines.slice(1))
    rows.push(`<div class="k"></div><div class="bill-value">${escapeHtml(line)}</div>`)

  if (address)
    rows.push(`<div class="k"></div><div class="bill-value addr">${escapeHtml(address)}</div>`)

  return `<div class="bill-grid">${rows.join('')}</div>`
}

const ABC_MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']

/** ABC dates read "November 2, 2026". */
function formatAbcDate(date: Date): string {
  if (Number.isNaN(date.getTime()))
    return ''

  return `${ABC_MONTHS[date.getMonth()]} ${date.getDate()}, ${date.getFullYear()}`
}

function debitNoteNumber(data: TuitionInvoicePrintData): string {
  const year = Number.isNaN(data.issueDate.getTime())
    ? ''
    : String(data.issueDate.getFullYear()).slice(2)

  return [data.clientCode?.trim(), data.invoiceNo.trim(), year].filter(Boolean).join('/')
}

const EMPTY_PAYMENT_HINT = 'Add bank_invoice in this Team Extra Details.'

const EMPTY_REMITTANCE_HINT = 'Add invoice_beneficiary in this Team Extra Details.'

function remittanceBlock(lines: TuitionInvoicePrintData['remittance']): string {
  const rows = (lines ?? []).filter(row => row.label.trim() && row.value.trim())

  if (!rows.length)
    return `<div class="pay hint">${EMPTY_REMITTANCE_HINT}</div>`

  const body = rows.map(row => (
    `<div><span class="rk">${escapeHtml(row.label.trim())}:</span> ${escapeHtml(row.value.trim())}</div>`
  )).join('')

  return `<div class="pay remittance"><div>Information for Remittance:</div>${body}</div>`
}

/** Both layouts pad to eight rows. More lines grow the table. */
const MIN_BODY_ROWS = 8

/**
 * DRJ debit note. Logo, letterhead, and footer are the fixed company images.
 * Payment text comes from the team JSON. An empty value prints a reminder.
 */
export function buildDebitNotePrintHtml(data: TuitionInvoicePrintData): string {
  const symbol = invoiceCurrencySymbol(data.currency)

  const rows = data.lines.filter(line => line.course.trim() || line.amount != null)

  const topRemark = data.topRemark?.trim() ?? ''

  const ecpa = data.debitNoteTemplate === 'ecpa'

  const abc = data.debitNoteTemplate === 'abc' || ecpa

  const detailed = data.printVersion === 'detailed'

  // Remark 1, then one empty row, then descriptions. One empty row under the last line.
  const leadRows = 1

  const minBodyRows = MIN_BODY_ROWS

  while (rows.length + (topRemark ? 1 : 0) + leadRows < minBodyRows)
    rows.push({ month: '', course: '', fee: null, qty: null, amount: null })

  const remarkRow = topRemark
    ? `        <tr>
          <td class="desc">${textBlock(topRemark)}</td>${detailCells(null, detailed, abc)}
          <td class="amt"></td>
        </tr>
`
    : ''

  const leadRow = leadRows
    ? `        <tr class="lead">
          <td class="desc"></td>${detailCells(null, detailed, abc)}
          <td class="amt"></td>
        </tr>
`
    : ''

  const trailRow = `        <tr class="lead">
          <td class="desc"></td>${detailCells(null, detailed, abc)}
          <td class="amt"></td>
        </tr>
`

  const total = data.lines.reduce((sum, line) => sum + (line.amount ?? 0), 0)

  const abcTotalRow = `        <tr class="sum">
          <td class="desc total-label"${detailed ? ' colspan="3"' : ''}>TOTAL</td>
          <td class="amt">${escapeHtml(`${symbol}${formatMoney(total)}`)}</td>
        </tr>`

  const bodyRows = `${remarkRow}${leadRow}${rows
    .map(line => {
      // "\n" is the short gap between fees. An empty description is a full blank row.
      const gap = line.course === '\n'
      const blank = gap || !line.course.trim()

      return `        <tr${gap ? ' class="spacer"' : ''}>
          <td class="desc">${blank ? '' : escapeHtml(line.course)}</td>${detailCells(blank ? null : line, detailed, abc)}
          <td class="amt">${blank ? '' : escapeHtml(formatMoneyOrDash(line.amount))}</td>
        </tr>`
    })
    .join('\n')}\n${trailRow}${abc ? `\n${abcTotalRow}` : ''}`

  const headRow = detailed
    ? `          <th class="desc">DESCRIPTION(S)</th>
          <th class="num">PRICE</th>
          <th class="qty">QTY</th>
          <th class="amt">AMOUNT (${escapeHtml(symbol)})</th>`
    : `          <th class="desc">DESCRIPTION(S)</th>
          <th class="amt">AMOUNT (${escapeHtml(symbol)})</th>`

  const bottomRemark = data.remark?.trim()
    ? `<div class="remark bottom">${textBlock(data.remark.trim())}</div>`
    : ''

  const logoSrc = ecpa
    ? (data.logoUrl || ECPA_DEBIT_NOTE_LOGO)
    : abc
      ? (data.logoUrl || '')
      : (data.logoUrl || DRJ_DEBIT_NOTE_LOGO)

  const letterheadSrc = data.letterheadUrl || DRJ_DEBIT_NOTE_LETTERHEAD

  const payment = data.paymentText?.trim()
    ? paymentBlock(data.paymentText.trim())
    : ''

  const year = Number.isNaN(data.issueDate.getTime())
    ? new Date().getFullYear()
    : data.issueDate.getFullYear()

  const heading = data.title === 'OFFICIAL RECEIPT' || data.title === 'CREDIT NOTE'
    ? data.title
    : 'DEBIT NOTE'

  const numberLabel = data.numberLabel?.trim() || (abc ? 'D/N no.:' : 'DN NO:')

  const numberText = abc || data.numberLabel ? data.invoiceNo.trim() : debitNoteNumber(data)

  const dateLabel = abc ? 'Date:' : 'DATE:'

  const dateText = abc ? formatAbcDate(data.issueDate) : formatDebitDate(data.issueDate)

  const letterheadNameHtml = data.letterheadName?.trim()
    ? `<div class="co-name">${escapeHtml(data.letterheadName.trim())}</div>`
    : '<div class="pay hint">Add letterhead_name in this Team Extra Details.</div>'

  const letterheadAddressHtml = data.letterheadAddress?.trim()
    ? `<div class="co-addr">${ecpa ? textBlock(data.letterheadAddress.trim()) : escapeHtml(data.letterheadAddress.trim())}</div>`
    : ''

  const letterheadContactHtml = data.letterheadContact?.trim()
    ? `<div class="co-tel">${ecpa ? textBlock(data.letterheadContact.trim()) : escapeHtml(data.letterheadContact.trim())}</div>`
    : ''

  const abcLogoHtml = logoSrc
    ? `<img class="logo abc-logo" src="${escapeHtml(logoSrc)}" alt="${ecpa ? escapeHtml(data.letterheadName?.trim() || 'ETERNITY CPA LIMITED') : ''}" />`
    : ''

  const billHtml = abc
    ? abcBillBlock(data)
    : `<div class="label">BILL TO:</div>
        ${billToBlock(data)}`

  const brandHeader = ecpa
    ? `<header class="brandbar">
      ${abcLogoHtml}
      <div class="letterhead-text">
        ${letterheadAddressHtml}
        ${letterheadContactHtml}
      </div>
    </header>`
    : abc
      ? `<header class="brandbar">
      ${abcLogoHtml}
      <div class="letterhead-text">
        ${letterheadNameHtml}
        ${letterheadAddressHtml}
        ${letterheadContactHtml}
      </div>
    </header>
    <div class="letterhead-rule"></div>`
      : `<header class="brandbar">
      <img class="logo" src="${escapeHtml(logoSrc)}" alt="" />
      <img class="wordmark" src="${escapeHtml(letterheadSrc)}" alt="DRJ INTERNATIONAL" />
    </header>`

  const meta = `<div class="meta">
      <div class="billto">
        ${billHtml}
      </div>
      <div class="refs">
        <div><span class="k">${escapeHtml(numberLabel)}</span> ${escapeHtml(numberText)}</div>
        <div><span class="k">${dateLabel}</span> ${escapeHtml(dateText)}</div>
      </div>
    </div>`

  const titleHtml = `<h1>${escapeHtml(heading)}</h1>`

  const totalTable = `<table class="total">
        <tr>
          <td>Total ${escapeHtml(symbol)}</td>
          <td class="amt">${escapeHtml(formatMoney(total))}</td>
        </tr>
      </table>`

  const dueText = data.dueText?.trim() || ABC_DUE

  const signatory = ecpa
    ? (data.signatory?.trim() || '')
    : (data.signatory?.trim() || data.letterheadName?.trim() || '')

  const signatoryHtml = signatory ? `<div>${escapeHtml(signatory)}</div>` : ''

  const payHtml = ecpa
    ? remittanceBlock(data.remittance)
    : payment
      ? `<div class="pay">${payment}</div>`
      : `<div class="pay hint">${EMPTY_PAYMENT_HINT}</div>`

  const signCaption = ecpa ? '<div class="sign-caption">Authorised signature</div>' : ''

  const closing = abc
    ? `${bottomRemark}
    <div class="due">${escapeHtml(dueText)}</div>
    ${payHtml}
    <div class="sign">
      <div>For and on behalf of</div>
      ${signatoryHtml}
      <div class="sign-line"></div>
      ${signCaption}
    </div>`
    : `<div class="after">
      <div class="after-notes">
        ${bottomRemark}
        ${payHtml}
      </div>
      ${totalTable}
    </div>

    <div class="foot">
    <svg class="foot-svg" viewBox="0 0 760 28" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Thank you for your business">
      <line x1="0" y1="2" x2="760" y2="2" stroke="#d5d5d5" stroke-width="1" />
      <text x="0" y="22" fill="#9a9a9a" font-family="Arial, Helvetica, sans-serif" font-size="11" letter-spacing="0.4">THANK YOU FOR YOUR BUSINESS</text>
      <text x="760" y="22" text-anchor="end" fill="#9a9a9a" font-family="Arial, Helvetica, sans-serif" font-size="11">© ${year} For more information, contact DRJ</text>
    </svg>
    </div>`

  return `<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8" />
  <title>${escapeHtml(heading)} ${escapeHtml(data.invoiceNo)} — ${escapeHtml(data.studentName)}</title>
  <style>
    * { box-sizing: border-box; }
    @page { size: A4 portrait; margin: 0; }
    html, body {
      margin: 0;
      padding: 0;
      background: #fff;
      color: #1a1a1a;
    }
    body {
      font-family: Arial, "Microsoft JhengHei", "PingFang HK", sans-serif;
      font-size: 12px;
    }
    .sheet {
      width: 210mm;
      /* Shorter than A4. A full 297mm sheet prints the footer onto page 2. */
      min-height: 282mm;
      margin: 0 auto;
      padding: 12mm 16mm 12mm;
      display: flex;
      flex-direction: column;
    }
    .brandbar {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 8mm;
    }
    .logo {
      width: 18mm;
      height: 18mm;
      object-fit: contain;
      flex: 0 0 auto;
    }
    .wordmark {
      width: auto;
      height: 52mm;
      max-width: 78%;
      object-fit: contain;
      object-position: right top;
    }
    .meta {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      margin-top: 8mm;
      gap: 12mm;
    }
    .billto {
      flex: 1 1 auto;
      min-width: 0;
      max-width: 95mm;
      padding-right: 8mm;
    }
    .billto .label {
      font-weight: 700;
      margin-bottom: 2px;
    }
    .billto .addr {
      max-width: 72mm;
      white-space: pre-wrap;
      overflow-wrap: break-word;
    }
    .refs {
      margin-left: auto;
      flex: 0 0 auto;
      white-space: nowrap;
    }
    .sheet:not(.abc) .refs {
      margin-right: 15mm;
    }
    .refs div { margin: 1px 0; }
    .refs .k {
      display: inline-block;
      width: 16mm;
      font-weight: 700;
    }
    h1 {
      text-align: center;
      font-size: 15px;
      font-weight: 700;
      letter-spacing: 0.06em;
      margin: 4mm 0 3mm;
    }
    table.items {
      width: 100%;
      border-collapse: collapse;
    }
    table.items th, table.items td {
      border: 1px solid #111;
    }
    table.items tbody td {
      border-top: none;
      border-bottom: none;
    }
    table.items tbody tr:last-child td {
      border-bottom: 1px solid #111;
    }
    table.items th {
      text-align: center;
      font-weight: 700;
      padding: 4px 8px;
    }
    table.items td.desc {
      padding: 0 8px;
      white-space: pre-wrap;
      text-align: left;
    }
    table.items td.amt {
      text-align: right;
    }
    table.items td.amt {
      width: ${detailed ? '22%' : '36%'};
      padding: 0 8px;
      white-space: nowrap;
    }
    table.items th.num, table.items td.num {
      width: 18%;
      padding: 0 8px;
      text-align: right;
      white-space: nowrap;
    }
    table.items th.qty, table.items td.qty {
      width: 10%;
      padding: 0 8px;
      text-align: right;
      white-space: nowrap;
    }
    table.items th.num, table.items th.qty, table.items th.amt {
      text-align: center;
    }
    .sheet:not(.abc) table.items th.desc {
      text-align: left;
    }
    .sheet:not(.abc) table.items th.amt {
      text-align: right;
    }
    table.items td.desc,
    table.items td.amt {
      vertical-align: bottom;
      line-height: 1.2;
    }
    .remark {
      line-height: 1.4;
      overflow-wrap: break-word;
    }
    .remark.bottom { margin: 2mm 0 0; }
    .after-notes .remark.bottom { margin: 0 6mm 0 0; }
    .after-notes .pay { padding-top: 3mm; }
    table.items tbody tr { height: 6.6mm; }
    table.items tbody tr.spacer { height: 3.3mm; line-height: 0; }
    table.items td { vertical-align: middle; }
    .after {
      display: grid;
      grid-template-columns: 1fr ${detailed ? '22%' : '36%'};
      align-items: start;
      margin-top: 4mm;
    }
    .total {
      width: 100%;
      border-collapse: collapse;
    }
    .total td {
      border: 1px solid #111;
      padding: 3px 8px;
      font-weight: 700;
      text-align: center;
    }
    .total td:first-child {
      border-right: none;
    }
    .total td.amt {
      border-left: none;
      text-align: right;
    }
    .pay {
      padding-top: 4mm;
      padding-right: 6mm;
      line-height: 1.45;
      font-size: 11px;
    }
    .pay.hint {
      color: #888;
      font-style: italic;
    }
    .foot {
      margin-top: auto;
      padding-top: 8mm;
      break-inside: avoid;
      page-break-inside: avoid;
    }
    .foot-svg {
      width: 100%;
      height: auto;
      display: block;
    }
    .sheet.abc .brandbar {
      justify-content: flex-start;
      align-items: center;
    }
    .sheet.abc .abc-logo {
      width: 46mm;
      height: auto;
      max-height: 28mm;
    }
    .sheet.ecpa .brandbar {
      justify-content: space-between;
      align-items: flex-start;
    }
    .sheet.ecpa .abc-logo {
      width: 92mm;
      max-height: 28mm;
    }
    .sheet.ecpa .letterhead-text {
      text-align: right;
      margin-left: auto;
      font-size: 9pt;
    }
    .sheet.abc .letterhead-rule {
      height: 2.8mm;
      margin-top: 1.5mm;
      border-radius: 0.3mm;
      background: linear-gradient(to bottom, #ffffff 0%, #f4f4f4 22%, #d5d5d5 58%, #9a9a9a 100%);
      -webkit-print-color-adjust: exact;
      print-color-adjust: exact;
    }
    .sheet.abc {
      font-family: "Times New Roman", Times, "PMingLiU", "Microsoft JhengHei", serif;
      font-size: 11pt;
      letter-spacing: 0.02em;
      line-height: 1.45;
    }
    .sheet.abc .letterhead-text { line-height: 1.5; }
    .sheet.abc .co-name { font-weight: 700; }
    .sheet.abc h1 {
      font-size: 16pt;
      letter-spacing: 0.14em;
      margin: 5mm 0 3mm;
      text-decoration: underline;
      text-underline-offset: 3px;
    }
    .sheet.abc table.items td.desc,
    .sheet.abc table.items td.amt {
      line-height: 1.5;
    }
    .sheet.abc table.items tbody tr { height: 7.6mm; }
    .sheet.abc table.items tbody tr.spacer,
    .sheet.abc table.items tbody tr.lead { height: 3.8mm; line-height: 0; }
    .sheet.abc table.items tbody tr.lead td { line-height: 0; font-size: 0; }
    .sheet.abc table.items th.amt,
    .sheet.abc table.items td.amt {
      width: 34mm;
      min-width: 34mm;
      max-width: 34mm;
      padding-left: 1.5mm;
      padding-right: 1.5mm;
      white-space: nowrap;
    }
    .sheet.abc table.items tbody tr.sum td {
      border-top: 1px solid #111;
      font-weight: 700;
      vertical-align: middle;
    }
    .sheet.abc tr.sum td.total-label {
      text-align: left;
      padding-left: 2mm;
    }
    .sheet.abc table.items th.desc { text-align: left; padding-left: 2mm; }
    .sheet.abc .due {
      font-size: 9pt;
      line-height: 1.35;
    }
    .sheet.abc .remark {
      font-size: 8.5pt;
      line-height: 1.35;
    }
    .sheet.abc .pay {
      font-size: 9pt;
      line-height: 1.8;
    }
    .sheet.abc .remark.bottom { margin: 2mm 0 0; }
    .sheet.abc .billto { max-width: 120mm; }
    .sheet.abc .bill-grid {
      display: grid;
      grid-template-columns: auto minmax(0, 1fr);
      column-gap: 3mm;
      align-items: start;
    }
    .sheet.abc .bill-grid .k, .sheet.abc .refs .k {
      width: auto;
      min-width: 0;
      margin-right: 0;
      font-weight: 700;
      white-space: nowrap;
    }
    .sheet.abc .bill-value.addr {
      max-width: none;
      white-space: pre-wrap;
      overflow-wrap: break-word;
    }
    .sheet.abc .due { margin-top: 6mm; }
    .sheet.abc .pay { padding-top: 4mm; padding-right: 0; }
    .sheet.abc .rk { display: inline-block; min-width: 32mm; }
    .sheet.abc .sign {
      margin-top: 4mm;
      margin-left: auto;
      width: max-content;
      max-width: 100%;
      text-align: right;
      font-family: "Times New Roman", Times, "PMingLiU", "Microsoft JhengHei", serif;
      font-size: 12px;
      letter-spacing: normal;
      font-weight: 700;
      line-height: 1.3;
      break-before: avoid;
      page-break-before: avoid;
      break-inside: avoid;
      page-break-inside: avoid;
    }
    .sheet.abc .sign-line {
      width: 100%;
      margin-top: 28mm;
      border-bottom: 1px solid #111;
    }
    .sheet.ecpa .pay {
      line-height: 1.4;
    }
    .sheet.ecpa .sign {
      width: 80mm;
      text-align: left;
    }
    .sheet.ecpa .sign-caption {
      margin-top: 1mm;
      font-style: italic;
      font-weight: 400;
      text-align: right;
    }
    @media print {
      html, body, .sheet { width: 210mm; margin: 0; }
      .sheet { min-height: 282mm; }
    }
  </style>
</head>
<body>
  <div class="sheet${abc ? ' abc' : ''}${ecpa ? ' ecpa' : ''}">
    ${brandHeader}

    ${abc && !ecpa ? `${titleHtml}\n    ${meta}` : `${meta}\n    ${titleHtml}`}

    <div class="${abc ? 'abc-body' : 'note-body'}">
    <table class="items">
      <thead>
        <tr>
${headRow}
        </tr>
      </thead>
      <tbody>
${bodyRows}
      </tbody>
    </table>
    </div>

    ${closing}
  </div>
</body>
</html>`
}
