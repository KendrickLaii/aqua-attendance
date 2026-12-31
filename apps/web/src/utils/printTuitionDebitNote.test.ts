import assert from 'node:assert/strict'
import { describe, it } from 'node:test'
import { buildDebitNotePrintHtml, debitNoteAttn, debitNoteFirmLocation, debitNoteLayoutForLocation, debitNotePrintFields, debitNoteTeamCopy } from './printTuitionDebitNote'
import type { TuitionInvoicePrintData } from './printTuitionInvoice'

function debitNote(over: Partial<TuitionInvoicePrintData> = {}): TuitionInvoicePrintData {
  return {
    invoiceNo: '202611001',
    issueDate: new Date(2026, 7, 19),
    studentName: '每運宏',
    lines: [
      { month: '', course: '公司章程', fee: 4000, qty: 1, amount: 4000 },
      { month: '', course: '公司印章', fee: 1500, qty: 1, amount: 1500 },
    ],
    template: 'debit-note',
    ...over,
  }
}

describe('printTuitionDebitNote', () => {
  it('prints bill-to, DN number, date, lines, and total on the DRJ debit note', () => {
    const html = buildDebitNotePrintHtml(debitNote())

    assert.match(html, /DEBIT NOTE/)
    assert.match(html, /BILL TO:/)
    assert.match(html, /每運宏/)
    assert.match(html, /DN NO:/)
    assert.match(html, /202611001\/26/)
    assert.match(html, /19\/8\/26/)
    assert.match(html, /公司章程/)
    assert.match(html, /4,000\.00/)
    assert.match(html, /1,500\.00/)
    assert.match(html, /5,500\.00/)
    assert.match(html, /<svg/)
    assert.match(html, /\/brands\/drj-letterhead\.png/)
    assert.match(html, /THANK YOU FOR YOUR BUSINESS/)
    assert.match(html, /min-height: 282mm/)
    assert.doesNotMatch(html, /min-height: 297mm/)
    assert.match(html, /\/brands\/drj-logo\.png/)
    assert.doesNotMatch(html, /BEASHKHH/)
    assert.match(html, /Add bank_invoice/)
    assert.doesNotMatch(html, /月份/)
    assert.match(html, /height: 52mm/)
    assert.match(html, /margin-right: 15mm/)
    assert.match(html, /<tr class="lead">/)

    const drjBody = html.match(/<tbody>([\s\S]*?)<\/tbody>/)

    assert.equal(drjBody?.[1].match(/<tr/g)?.length, 9)
    assert.match(html, /th\.desc \{\s*text-align: left/)
    assert.match(html, /th\.amt \{\s*text-align: right/)
    assert.match(html, /td\.amt \{\s*vertical-align: bottom/)
  })

  it('prints DEBIT NOTE for an invoice title and keeps a credit note title', () => {
    const invoice = buildDebitNotePrintHtml(debitNote({ title: 'INVOICE' }))
    const credit = buildDebitNotePrintHtml(debitNote({ title: 'CREDIT NOTE' }))

    assert.match(invoice, />DEBIT NOTE</)
    assert.doesNotMatch(invoice, />INVOICE</)
    assert.match(credit, />CREDIT NOTE</)
  })

  it('keeps the total beside remark 2 and bolds marked payment words', () => {
    const html = buildDebitNotePrintHtml(debitNote({
      remark: 'Please settle this month.',
      paymentText: 'Cheque payable to **DRJ Limited**／「**施韋策有限公司**」\nA/C Name: **DRJ Limited**',
    }))

    const notesAt = html.indexOf('class="after-notes"')
    const remarkAt = html.indexOf('Please settle this month.')
    const payAt = html.indexOf('Cheque payable to')
    const totalAt = html.indexOf('class="total"')

    assert.ok(notesAt >= 0 && remarkAt > notesAt && payAt > remarkAt && totalAt > notesAt)
    assert.match(html, /<strong>DRJ Limited<\/strong>/)
    assert.match(html, /<strong>施韋策有限公司<\/strong>/)
    assert.equal(html.match(/<strong>DRJ Limited<\/strong>/g)?.length, 2)
  })

  it('prints the client address, code, and day-first date on a debit note', () => {
    const html = buildDebitNotePrintHtml(debitNote({
      invoiceNo: '2221',
      studentName: '每運宏 (ZA250204)',
      clientCode: 'ZA250204',
      billTo: '15/F, Tower 2',
      issueDate: new Date(2026, 10, 13),
    }))

    assert.match(html, /<div class="who">每運宏<\/div><div class="addr">15\/F, Tower\u00A02<\/div>/)
    assert.match(html, /ZA250204\/2221\/26/)
    assert.match(html, /13\/11\/26/)
  })

  it('wraps a bill-to address after commas and keeps each phrase together', () => {
    const html = buildDebitNotePrintHtml(debitNote({
      billTo: 'Hung To Road, Kwun Tong, Hong Kong',
    }))

    assert.match(html, /Hung\u00A0To\u00A0Road, Kwun\u00A0Tong, Hong\u00A0Kong/)
  })

  it('prints team payment text and leaves the block empty when it is missing', () => {
    const copy = debitNoteTeamCopy({
      details: {
        bank_invoice: 'Pay by FPS',
        invoice_footer: 'Thank you\nDRJ',
        floor: '15',
      },
    })

    assert.equal(copy.paymentText, 'Pay by FPS')

    const html = buildDebitNotePrintHtml(debitNote({
      paymentText: copy.paymentText,
    }))

    assert.match(html, /Pay by FPS/)
    assert.match(html, /THANK YOU FOR YOUR BUSINESS/)
    assert.doesNotMatch(html, /Thank you<br>DRJ/)

    const empty = buildDebitNotePrintHtml(debitNote())

    assert.match(empty, /Add bank_invoice/)
  })

  it('leaves a zero DRJ line amount blank', () => {
    const html = buildDebitNotePrintHtml(debitNote({
      lines: [
        { month: '', course: 'Add:', fee: 0, qty: 0, amount: 0 },
        { month: '', course: 'Annual Government Fee', fee: 9678, qty: 1, amount: 9678 },
      ],
    }))

    assert.match(html, /Add:/)
    assert.doesNotMatch(html, /<td class="amt">-<\/td>/)
    assert.doesNotMatch(html, /<td class="amt">0<\/td>/)
    assert.match(html, /9,678\.00/)
  })

  it('prints a full empty line and a half-height gap between fees', () => {
    const html = buildDebitNotePrintHtml(debitNote({
      lines: [
        { month: '', course: 'Annual fee', fee: 2000, qty: 1, amount: 2000 },
        { month: '', course: '', fee: 0, qty: 0, amount: 0 },
        { month: '', course: '\n', fee: 0, qty: 0, amount: 0 },
        { month: '', course: 'Address', fee: 1000, qty: 1, amount: 1000 },
      ],
    }))

    assert.match(html, /Annual fee/)
    assert.match(html, /Address/)
    assert.equal(html.match(/<tr class="spacer">/g)?.length, 1)
    assert.match(html, /tr\.spacer \{ height: 3\.3mm/)
    assert.doesNotMatch(html, /<td class="amt">-<\/td>/)
  })

  it('prints the ABC letterhead, invoice number, long date, attn, and remittance', () => {
    const copy = debitNoteTeamCopy({
      details: {
        letterhead_name: 'ACCOUNTING AND BUSINESS CONSULTANCY LIMITED',
        letterhead_address: 'Room 3203, 32/F., W50, 50 Wong Chuk Hang Road, Hong Kong',
        letterhead_contact: 'Tel: +852 3705-3822   Fax: +852 3705-3823',
        invoice_beneficiary: 'ACCOUNTING AND BUSINESS CONSULTANCY LIMITED',
        invoice_account_no: '658-139597-838',
        invoice_fps_id: '113793624',
        invoice_bank_name: 'HSBC Hong Kong',
        invoice_branch_address: '1 Queen\'s Road Central, Hong Kong',
        invoice_bank_code: '004 (for local payment)',
        invoice_swift: 'HSBCHKHHHKH',
        invoice_signatory: 'Accounting and Business Consultancy Limited',
        bank_invoice: 'Pay by FPS',
      },
    })

    assert.equal(copy.paymentText, 'Pay by FPS')
    assert.equal(copy.remittance.length, 7)

    const drjHtml = buildDebitNotePrintHtml(debitNote({
      paymentText: copy.paymentText,
      letterheadName: copy.letterheadName,
    }))

    assert.match(drjHtml, /Pay by FPS/)
    assert.match(drjHtml, /DN NO:/)
    assert.doesNotMatch(drjHtml, /For and on behalf of/)

    const html = buildDebitNotePrintHtml(debitNote({
      debitNoteTemplate: 'abc',
      logoUrl: '/uploads/abc-logo.png',
      studentName: 'Tin Garden Project Consultant Company Limited (TG1)',
      clientCode: 'TG1',
      billTo: '(by email)',
      attn: 'Mr. Wong Kin Lung',
      issueDate: new Date(2026, 10, 2),
      invoiceNo: '202611001',
      letterheadName: copy.letterheadName,
      letterheadAddress: copy.letterheadAddress,
      letterheadContact: copy.letterheadContact,
      dueText: copy.dueText,
      paymentText: 'Cheque payable to **ABC Limited**',
      signatory: copy.signatory,
      printVersion: 'detailed',
    }))

    assert.match(html, /class="sheet abc"/)
    assert.match(html, /font-family: Arial/)
    assert.match(html, /\.sheet\.abc \.sign \{[^}]*Times New Roman/)
    assert.doesNotMatch(html, /\.sheet\.abc \.sign \{[^}]*Arial/)
    assert.match(html, /Times New Roman/)
    assert.match(html, /font-size: 11pt/)
    assert.match(html, /font-size: 16pt/)
    assert.match(html, /width: 34mm/)
    assert.match(html, /\.sheet\.abc \.pay \{[^}]*line-height: 1\.8/)
    assert.match(html, /\.sheet\.abc \.remark \{[^}]*font-size: 8\.5pt/)
    assert.match(html, /\.sheet\.abc \.remark \{[^}]*line-height: 1\.35/)
    assert.match(html, /\.sheet\.abc \.pay \{ padding-top: 4mm/)
    assert.match(html, /font-size: 15px/)
    assert.match(html, /font-size: 12px/)
    assert.doesNotMatch(html, /font-size: 22px/)
    assert.doesNotMatch(html, /font-size: 13px/)
    assert.match(html, /<div class="letterhead-rule"><\/div>/)
    assert.doesNotMatch(drjHtml, /<div class="letterhead-rule">/)
    assert.match(html, /\/uploads\/abc-logo\.png/)
    assert.match(html, /ACCOUNTING AND BUSINESS CONSULTANCY LIMITED/)
    assert.match(html, /Tel: \+852 3705-3822/)
    assert.match(html, />DEBIT NOTE</)
    assert.match(html, /class="bill-grid"/)
    assert.match(html, /Bill to:/)
    assert.match(html, /bill-value">Tin Garden Project Consultant Company Limited</)
    assert.match(html, /Attn:/)
    assert.match(html, /Mr\. Wong Kin Lung/)
    assert.match(html, /class="bill-value addr">\(by\u00A0email\)/)
    assert.ok(html.indexOf('Tin Garden') < html.indexOf('Mr. Wong Kin Lung'))
    assert.ok(html.indexOf('Mr. Wong Kin Lung') < html.indexOf('(by\u00A0email)'))
    assert.match(html, /width: max-content/)
    assert.doesNotMatch(html, /Authorised signature/)
    assert.match(html, /\.sign-line \{\s*width: 100%/)
    assert.match(html, /margin-top: 28mm/)
    assert.match(html, /th\.desc \{ text-align: left/)
    assert.match(html, /font-size: 9pt/)
    assert.match(html, /class="abc-body"/)
    assert.match(html, /D\/N no\.:/)
    assert.match(html, /202611001/)
    assert.doesNotMatch(html, /202611001\/26/)
    assert.match(html, /November 2, 2026/)
    assert.match(html, /PRICE/)
    assert.match(html, /QTY/)
    assert.match(html, /This debit note is due on presents\./)
    assert.match(html, /Cheque payable to <strong>ABC Limited<\/strong>/)
    assert.doesNotMatch(html, /Information for Remittance:/)
    assert.doesNotMatch(html, /658-139597-838/)
    assert.match(html, /For and on behalf of/)
    assert.match(html, /class="sign-line"/)
    assert.match(html, /text-decoration: underline/)
    assert.match(html, /Accounting and Business Consultancy Limited/)
    assert.doesNotMatch(html, /Pay by FPS/)
    assert.doesNotMatch(html, /<svg/)
    assert.doesNotMatch(html, /THANK YOU FOR YOUR BUSINESS/)
    assert.doesNotMatch(html, /drj-letterhead/)

    const body = html.match(/<tbody>([\s\S]*?)<\/tbody>/)

    assert.equal(body?.[1].match(/<tr/g)?.length, 10)
    assert.match(html, /<tr class="lead">/)
    assert.match(html, /tr\.spacer \{ height: 3\.3mm/)
    assert.doesNotMatch(html, /tbody tr \{ height: auto/)
    assert.doesNotMatch(html, /late filing of Annual Return/)
  })

  it('leaves a zero ABC amount blank and keeps a number range in the address', () => {
    const html = buildDebitNotePrintHtml(debitNote({
      debitNoteTemplate: 'abc',
      attn: 'Chin Chak Fung',
      billTo: 'Room B, 5/F, Wing Chai Industrial Building, 27-29 Ng Fong Street',
      lines: [
        { month: '', course: 'Ruri Film Limited (proposal name)', fee: 0, qty: 0, amount: 0 },
        { month: '', course: 'Disbursements:-', fee: 0, qty: 0, amount: 0 },
        { month: '', course: 'Company formation', fee: 3000, qty: 1, amount: 3000 },
      ],
    }))

    assert.doesNotMatch(html, /<td class="amt">-<\/td>/)
    assert.doesNotMatch(html, /<td class="amt">0<\/td>/)
    assert.match(html, /3,000\.00/)
    assert.match(html, /27\u201129/)
    assert.match(html, /bill-value">Chin Chak Fung</)
  })

  it('leaves ABC version 2 price and qty blank when the amount is zero', () => {
    const html = buildDebitNotePrintHtml(debitNote({
      debitNoteTemplate: 'abc',
      printVersion: 'detailed',
      lines: [
        { month: '', course: 'Disbursements:-', fee: 0, qty: 1, amount: 0 },
        { month: '', course: 'Company formation', fee: 3000, qty: 1, amount: 3000 },
      ],
    }))

    assert.doesNotMatch(html, /<td class="num">-<\/td>/)
    assert.doesNotMatch(html, /<td class="qty">-<\/td>/)
    assert.doesNotMatch(html, /<td class="amt">-<\/td>/)
    assert.match(html, /<td class="num">3,000\.00<\/td>/)
    assert.match(html, /<td class="qty">1<\/td>/)
  })

  it('prints remark 1 before the blank row and leaves a blank row at the bottom', () => {
    for (const layout of [undefined, 'abc'] as const) {
      const html = buildDebitNotePrintHtml(debitNote({
        debitNoteTemplate: layout,
        topRemark: 'Quote this number',
        lines: [{ month: '', course: 'Fee', fee: 1, qty: 1, amount: 1 }],
      }))

      const remarkAt = html.indexOf('Quote this number')

      const leadAt = html.indexOf('class="lead"')

      assert.ok(remarkAt >= 0 && leadAt > remarkAt)
      assert.equal(html.match(/class="lead"/g)?.length, 2)
    }
  })

  it('places an ABC remark under the total and shrinks the amount column', () => {
    const html = buildDebitNotePrintHtml(debitNote({
      debitNoteTemplate: 'abc',
      issueDate: new Date(2026, 9, 13),
      annualReturnDeadline: new Date(2026, 10, 16),
      remark: 'late filing of Annual Return',
      lines: [
        { month: '', course: 'Preparing and filing the Year 2026 Annual Return', fee: 1000, qty: 1, amount: 1000 },
      ],
    }))

    assert.match(html, /October 13, 2026/)
    assert.doesNotMatch(html, /November 16, 2026/)
    assert.doesNotMatch(html, /class="annual-return"/)
    assert.match(html, /late filing of Annual Return/)
    assert.match(html, /width: 34mm/)
    assert.match(html, /tr\.sum td \{\s*border-top: 1px solid #111/)
    assert.match(html, />TOTAL</)
    assert.match(html, /HK\$1,000\.00/)

    const remarkAt = html.indexOf('class="remark bottom"')

    const totalAt = html.indexOf('class="sum"')

    assert.ok(totalAt >= 0 && remarkAt > totalAt)
    assert.doesNotMatch(html, /class="after-notes"/)
  })

  it('reads Attn from the contact person name', () => {
    assert.equal(debitNoteAttn({ emergency_contact_name: 'Ma Miu Wan' }), 'Ma Miu Wan')
    assert.equal(debitNoteAttn({ emergency_contact_name: '  ' }), '')
    assert.equal(debitNoteAttn({}), '')
  })

  it('uses a receipt heading and number when asked', () => {
    const html = buildDebitNotePrintHtml(debitNote({
      title: 'OFFICIAL RECEIPT',
      numberLabel: 'NO.',
      invoiceNo: 'R-18',
    }))

    assert.match(html, /OFFICIAL RECEIPT/)
    assert.match(html, /NO\./)
    assert.match(html, /R-18/)
    assert.doesNotMatch(html, /DN NO:/)
  })

  it('picks the ABC or DRJ team by code, then by name', () => {
    const can = { code: 'CAN', name_en: 'CAN test', name_zh: null, details: {} }
    const abc = { code: 'AB1', name_en: 'ABC Ltd', name_zh: null, details: { letterhead_name: 'ABC' } }
    const drj = { code: 'DRJ', name_en: 'DRJ International', name_zh: null, details: {} }

    assert.equal(debitNoteFirmLocation([can, abc, drj], 'abc'), abc)
    assert.equal(debitNoteFirmLocation([can, abc, drj], 'drj'), drj)
    assert.equal(debitNoteFirmLocation([can], 'abc'), undefined)
  })

  it('reads ABC payment from the firm team, like DRJ', () => {
    const fields = debitNotePrintFields(
      debitNoteTeamCopy({ details: { letterhead_name: 'ABC LTD', bank_invoice: 'Pay **ABC**' } }),
      debitNoteTeamCopy({ details: { invoice_beneficiary: 'CAN LTD', invoice_account_no: '123', bank_invoice: 'Bill team' } }),
    )

    assert.equal(fields.letterheadName, 'ABC LTD')
    assert.equal(fields.paymentText, 'Pay **ABC**')
    assert.equal(
      debitNoteTeamCopy({ details: { invoice_payment: 'Old text' } }).paymentText,
      'Old text',
    )
    assert.equal(
      debitNoteTeamCopy({ details: { bank_invoice: 'New text', invoice_payment: 'Old text' } }).paymentText,
      'New text',
    )
  })

  it('prints the E.CPA debit note under the address with remittance from Extra Details', () => {
    const copy = debitNoteTeamCopy({
      details: {
        letterhead_name: 'ETERNITY CPA LIMITED',
        letterhead_address: 'Room 3203, 32nd Floor, W50,\n50 Wong Chuk Hang Road, Hong Kong.',
        letterhead_contact: '電話 Tel: (852) 3705-3822\n傳真 Fax: (852) 3705-3823',
        invoice_beneficiary: 'Eternity CPA Limited',
        invoice_account_no: '746-051580-838',
        invoice_fps_id: '127296762',
        invoice_bank_name: 'HSBC Hong Kong',
        invoice_branch_address: '1 Queen\'s Road Central, Hong Kong',
        invoice_bank_code: '004 (for local payment)',
        invoice_swift: 'HSBCHKHHHKH',
        invoice_signatory: 'Eternity CPA Limited',
        bank_invoice: 'Do not print this ABC payment text',
      },
    })

    const html = buildDebitNotePrintHtml(debitNote({
      debitNoteTemplate: 'ecpa',
      logoUrl: '/brands/ecpa-logo.png',
      studentName: 'China Merchants International Co., Limited',
      billTo: 'Room 3707, 37/F., Hong Kong Plaza,\n188 Connaught Road West, Sai Ying Pun,\nHong Kong',
      issueDate: new Date(2026, 11, 21),
      invoiceNo: '202612006',
      letterheadName: copy.letterheadName,
      letterheadAddress: copy.letterheadAddress,
      letterheadContact: copy.letterheadContact,
      remittance: copy.remittance,
      signatory: copy.signatory,
      paymentText: copy.paymentText,
      printVersion: 'detailed',
    }))

    assert.match(html, /class="sheet abc ecpa"/)
    assert.match(html, /\/brands\/ecpa-logo\.png/)
    assert.match(html, /ETERNITY CPA LIMITED/)
    assert.match(html, /Room 3203, 32nd Floor, W50/)
    assert.match(html, /電話 Tel: \(852\) 3705-3822/)
    assert.match(html, /傳真 Fax: \(852\) 3705-3823/)
    assert.doesNotMatch(html, /<div class="letterhead-rule"><\/div>/)
    assert.match(html, /Bill to:/)
    assert.match(html, /China Merchants International Co\., Limited/)
    assert.match(html, /D\/N no\.:/)
    assert.match(html, /202612006/)
    assert.match(html, /December 21, 2026/)
    assert.match(html, />DEBIT NOTE</)
    assert.ok(html.indexOf('China Merchants') < html.indexOf('>DEBIT NOTE<'))
    assert.ok(html.indexOf('Hong Kong Plaza') < html.indexOf('>DEBIT NOTE<'))
    assert.match(html, /PRICE/)
    assert.match(html, /QTY/)
    assert.match(html, /Information for Remittance:/)
    assert.match(html, /Beneficiary:/)
    assert.match(html, /Eternity CPA Limited/)
    assert.match(html, /746-051580-838/)
    assert.match(html, /127296762/)
    assert.match(html, /HSBC Hong Kong/)
    assert.match(html, /1 Queen&#39;s Road Central, Hong Kong|1 Queen's Road Central, Hong Kong/)
    assert.match(html, /004 \(for local payment\)/)
    assert.match(html, /HSBCHKHHHKH/)
    assert.match(html, /For and on behalf of/)
    assert.match(html, /Authorised signature/)
    assert.match(html, /\.sheet\.ecpa \.letterhead-text \{[^}]*font-size: 9pt/)
    assert.match(html, /\.sheet\.abc \.pay \{[^}]*font-size: 9pt/)
    assert.match(html, /\.sheet\.ecpa \.pay \{[^}]*line-height: 1\.4/)
    assert.match(html, /\.sheet\.abc \.pay \{[^}]*line-height: 1\.8/)
    assert.match(html, /\.sheet\.ecpa \.sign \{[^}]*width: 80mm/)
    assert.match(html, /\.sheet\.ecpa \.sign \{[^}]*text-align: left/)
    assert.match(html, /\.sheet\.ecpa \.sign-caption \{[^}]*text-align: right/)
    assert.match(html, /\.sheet\.abc \.sign \{[^}]*width: max-content/)
    assert.doesNotMatch(html, /Do not print this ABC payment text/)
    assert.doesNotMatch(html, /ETERNITY CPA LIMITED<\/div>\s*<div class="sign-line"/)
    assert.doesNotMatch(html, /<svg/)
    assert.doesNotMatch(html, /THANK YOU FOR YOUR BUSINESS/)
  })

  it('keeps ABC debit note above Bill to and still hides remittance lines', () => {
    const html = buildDebitNotePrintHtml(debitNote({
      debitNoteTemplate: 'abc',
      studentName: 'Tin Garden Project Consultant Company Limited',
      billTo: '(by email)',
      remittance: [{ label: 'Beneficiary', value: 'ACCOUNTING AND BUSINESS CONSULTANCY LIMITED' }],
      paymentText: 'Cheque payable to ABC Limited',
    }))

    assert.ok(html.indexOf('>DEBIT NOTE<') < html.indexOf('Bill to:'))
    assert.doesNotMatch(html, /Information for Remittance:/)
    assert.match(html, /Cheque payable to ABC Limited/)
    assert.doesNotMatch(html, /Authorised signature/)
  })

  it('picks the E.CPA team by code, then by name', () => {
    const can = { code: 'CAN', name_en: 'CAN test', name_zh: null, details: {} }
    const ecpa = { code: 'E.CPA', name_en: 'Eternity CPA Limited', name_zh: '恆智會計師事務所有限公司', details: {} }
    const abc = { code: 'ABC', name_en: 'ABC Ltd', name_zh: null, details: {} }

    assert.equal(debitNoteFirmLocation([can, ecpa, abc], 'ecpa'), ecpa)
    assert.equal(debitNoteFirmLocation([can, abc], 'ecpa'), undefined)
  })

  it('uses the invoice Team for print layout and defaults to DRJ', () => {
    const abc = { code: 'ABC', name_en: 'ABC Ltd', name_zh: null }
    const ecpa = { code: 'ECPA', name_en: 'Eternity CPA Limited', name_zh: null }
    const drj = { code: 'DRJ', name_en: 'DRJ', name_zh: null }
    const other = { code: 'CCTH-DEMO', name_en: 'Demo Team', name_zh: null }

    assert.equal(debitNoteLayoutForLocation(abc), 'abc')
    assert.equal(debitNoteLayoutForLocation(ecpa), 'ecpa')
    assert.equal(debitNoteLayoutForLocation(drj), 'drj')
    assert.equal(debitNoteLayoutForLocation(other), 'drj')
    assert.equal(debitNoteLayoutForLocation(undefined), 'drj')
    assert.equal(debitNoteLayoutForLocation(null), 'drj')
  })
})
