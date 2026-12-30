import assert from 'node:assert/strict'
import { describe, it } from 'node:test'
import { type TimesheetDashboardPrint, buildTimesheetDashboardHtml } from './printTimesheetDashboard'

const base: TimesheetDashboardPrint = {
  firmName: 'Example CPA Limited',
  period: '2026-12-01 to 2026-12-31',
  scope: ['Staff: <Amy>'],
  cards: [{ label: 'Total Logged Hours', value: '8.0' }],
  sections: [{ title: 'A. Summary', note: '', head: [{ text: 'Hours', numeric: true }], rows: [{ bold: true, cells: [{ text: '8.0', numeric: true }] }] }],
  printedAt: '2026-12-30 22:00',
}

describe('buildTimesheetDashboardHtml', () => {
  it('uses the site firm name and prints four sign-offs', () => {
    const html = buildTimesheetDashboardHtml(base)

    assert.match(html, /in compliance with Example CPA Limited's HKSQM 1/)
    assert.equal(html.match(/Date:<span>/g)?.length, 4)
    assert.match(html, /Initials:/)
  })

  it('escapes text and falls back without a firm name', () => {
    const html = buildTimesheetDashboardHtml({ ...base, firmName: '' })

    assert.match(html, /Staff: &lt;Amy&gt;/)
    assert.match(html, /with the firm's HKSQM 1/)
    assert.match(html, /<td class="num">8\.0<\/td>/)
  })
})
