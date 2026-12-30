export interface PrintCell {
  text: string
  numeric?: boolean
  span?: number
}

export interface PrintSection {
  title: string
  note: string
  head: PrintCell[]
  rows: { cells: PrintCell[]; bold?: boolean }[]
}

export interface TimesheetDashboardPrint {
  firmName: string
  period: string
  scope: string[]
  cards: { label: string; value: string }[]
  sections: PrintSection[]
  printedAt: string
}

const SIGN_OFFS = [
  { title: '1. Prepared By (Staff / Mgr / Partner):', mark: 'Signature' },
  { title: '2. Reviewed By (Engagement Mgr / EP):', mark: 'Signature' },
  { title: '3. HKSQM 1 Workload Review (QMP):', mark: 'Signature' },
  { title: '4. HR & Admin Collection Verified:', mark: 'Initials' },
]

function escapeHtml(value: string) {
  return value
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
}

function cell(tag: 'td' | 'th', c: PrintCell) {
  const attrs = `${c.numeric ? ' class="num"' : ''}${c.span && c.span > 1 ? ` colspan="${c.span}"` : ''}`

  return `<${tag}${attrs}>${escapeHtml(c.text)}</${tag}>`
}

/** Copy the dashboard's tables as plain text, so the printout matches the screen. */
export function readPrintSections(root: ParentNode): PrintSection[] {
  const text = (el: Element | null) => (el?.textContent ?? '').replace(/\s+/g, ' ').trim()

  const read = (el: HTMLTableCellElement): PrintCell => ({
    text: el.children.length > 1 && el.children[0].tagName === 'DIV'
      ? Array.from(el.children).map(text).join('; ')
      : text(el),
    numeric: el.classList.contains('text-end'),
    span: el.colSpan,
  })

  return Array.from(root.querySelectorAll('[data-print-section]')).map(section => ({
    title: text(section.querySelector('.v-card-title')),
    note: text(section.querySelector('.v-card-subtitle')),
    head: Array.from(section.querySelectorAll<HTMLTableCellElement>('thead th')).map(read),
    rows: Array.from(section.querySelectorAll('tbody tr')).map(row => ({
      bold: row.classList.contains('font-weight-bold'),
      cells: Array.from(row.querySelectorAll<HTMLTableCellElement>('td')).map(read),
    })),
  }))
}

export function buildTimesheetDashboardHtml(o: TimesheetDashboardPrint): string {
  const firm = o.firmName.trim()
  const owner = firm ? `${escapeHtml(firm)}'s` : 'the firm\'s'

  const sections = o.sections.map(s => `<section>
    <h2>${escapeHtml(s.title)}</h2>
    ${s.note ? `<p class="note">${escapeHtml(s.note)}</p>` : ''}
    <table>
      <thead><tr>${s.head.map(c => cell('th', c)).join('')}</tr></thead>
      <tbody>${s.rows.map(r => `<tr${r.bold ? ' class="bold"' : ''}>${r.cells.map(c => cell('td', c)).join('')}</tr>`).join('')}</tbody>
    </table>
  </section>`).join('')

  return `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Timesheet Summary — ${escapeHtml(o.period)}</title>
  <style>
    @page { size: A4 landscape; margin: 12mm; }
    * { box-sizing: border-box; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
    body { margin: 0; font: 10px/1.4 Arial, "Microsoft JhengHei", sans-serif; color: #111; }
    h1 { margin: 0 0 4px; font-size: 16px; }
    h2 { margin: 14px 0 2px; font-size: 12px; break-after: avoid; }
    p { margin: 0 0 4px; }
    .note { color: #555; break-after: avoid; }
    .cards { display: flex; gap: 8px; margin-top: 10px; }
    .cards div { flex: 1; border: 1px solid #bbb; padding: 6px 8px; }
    .cards b { display: block; font-size: 14px; }
    table { width: 100%; border-collapse: collapse; }
    th, td { border: 1px solid #bbb; padding: 3px 5px; text-align: left; vertical-align: top; }
    th { background: #eee; }
    tr { break-inside: avoid; }
    .num { text-align: right; font-variant-numeric: tabular-nums; }
    .bold td { font-weight: bold; background: #f6f6f6; }
    .signoff { break-inside: avoid; }
    .signs { display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-top: 10px; }
    .signs div { border: 1px solid #bbb; padding: 8px; }
    .line { display: flex; gap: 6px; margin-top: 22px; }
    .line span { flex: 1; border-bottom: 1px solid #111; }
    footer { margin-top: 12px; color: #666; font-size: 9px; }
  </style>
</head>
<body>
  <h1>${firm ? `${escapeHtml(firm)} — ` : ''}AFRC Resource Management &amp; HKSQM 1 Summary</h1>
  <p><b>Period:</b> ${escapeHtml(o.period)}</p>
  <p>${o.scope.map(escapeHtml).join(' · ')}</p>
  <div class="cards">${o.cards.map(c => `<div>${escapeHtml(c.label)}<b>${escapeHtml(c.value)}</b></div>`).join('')}</div>
  ${sections}
  <section class="signoff">
    <h2>F. Periodic Governance Declaration &amp; Sign-off (HKSQM 1 / AFRC Inspection Evidence)</h2>
    <p>Declaration: I confirm that all chargeable and non-chargeable hours (including overtime) recorded in this timesheet represent actual time incurred contemporaneously, without budget suppression or post-sign-off backdating, in compliance with ${owner} HKSQM 1 Quality Management Manual.</p>
    <div class="signs">${SIGN_OFFS.map(s => `<div><b>${escapeHtml(s.title)}</b><p class="line">${s.mark}:<span></span></p><p class="line">Date:<span></span></p></div>`).join('')}</div>
  </section>
  <footer>Printed ${escapeHtml(o.printedAt)} (Hong Kong time)</footer>
</body>
</html>`
}

/** Call synchronously from a click handler (pop-up blockers). */
export function printTimesheetDashboard(options: TimesheetDashboardPrint) {
  const printWindow = window.open('about:blank', '_blank')
  if (!printWindow)
    throw new Error('Pop-up blocked. Allow pop-ups to print the summary.')

  printWindow.document.open()
  printWindow.document.write(buildTimesheetDashboardHtml(options))
  printWindow.document.close()
  printWindow.focus()
  printWindow.print()
}
