<script setup lang="ts">
import {
  type TuitionInvoice,
  type TuitionInvoiceGenerateResult,
  type TuitionInvoiceStatus,
  deleteTuitionInvoice,
  generateTuitionInvoices,
  getNextInvoiceNo,
  listAllTuitionInvoices,
  updateTuitionInvoice,
} from '@/api/attendance/tuitionInvoices'
import { type LocationItem, listLocations } from '@/api/attendance/locations'
import { type Unit, getUnit, listAllUnits } from '@/api/attendance/units'
import InvoiceBillsSection, { type InvoiceSortKey } from '@/components/attendance/invoices/InvoiceBillsSection.vue'
import InvoiceManualDialog from '@/components/attendance/invoices/InvoiceManualDialog.vue'
import InvoicePrintVersionDialog from '@/components/attendance/invoices/InvoicePrintVersionDialog.vue'
import DateRangePresets from '@/components/attendance/jobManagement/DateRangePresets.vue'
import StatCards from '@/components/attendance/StatCards.vue'
import { resolvePrintLogoUrl } from '@/api/attendance/uploads'
import { formatApiError } from '@/utils/formatApiDetail'
import { useAutoClearAlerts } from '@/composables/useAutoClearAlert'
import { useBranding } from '@/composables/useBranding'
import {
  GENERATE_CONFIRM,
  INVOICE_CANCEL_GENERATED,
  REMOVE_CANCELLED_INVOICE,
} from '@/utils/billingStaffCopy'
import {
  buildInvoiceListCsv,
  classPreview,
  filterChargeInvoices,
  filterCreditNoteInvoices,
  formatInvoiceMoney,
  formatMoneyByCurrency,
  invoiceOpenedBy,
  invoicePrintHeaderFromLocation,
  invoiceStatusColor,
  invoiceStatusFilters,
  invoiceStatusLabel,
  invoiceStatusTotals,
  invoiceStudentLabel,
  isChargeInvoice,
  isCreditInvoice,
  locationTitle,
  mergeCurrencyTotals,
} from '@/utils/invoiceDisplay'
import { toIsoDate } from '@/utils/shiftDisplay'
import {
  type TuitionInvoicePrintChoice,
  type TuitionInvoicePrintLayout,
  invoiceMonthLabel,
  openTuitionInvoicePrintPlaceholder,
  printTuitionInvoice,
  tuitionInvoicePrintData,
} from '@/utils/printTuitionInvoice'
import { debitNoteAttn, debitNoteFirmLocation, debitNotePrintFields, debitNotePrintLayout, debitNoteTeamCopy } from '@/utils/printTuitionDebitNote'
import { type CancellableTableSort, type SortValue, compareSortValues, cycleSort } from '@/utils/tableSort'

const props = withDefaults(defineProps<{
  variant?: 'invoice' | 'credit'
}>(), {
  variant: 'invoice',
})

const { brand, t } = useBranding()

const isCreditPage = computed(() => props.variant === 'credit')
const isCpa = computed(() => brand.value.key === 'cpa')

const router = useRouter()
const { ensureAccess } = useAttendanceAdminGate()

const {
  yearMonth,
  parsed: parsedYearMonth,
  monthLabel,
  changeMonth,
  toCurrentMonth,
} = useYearMonth()

const {
  page,
  pageSize,
  pageSizeOptions,
  totalCount,
  totalPages,
  listCaption: pagedListCaption,
  resetPage,
} = usePagedList({ pageSize: 40 })

const invoices = ref<TuitionInvoice[]>([])
const loading = ref(true)
const generating = ref(false)
const loadError = ref('')
const generateError = ref('')
const generateSuccess = ref('')
const generateResult = ref<TuitionInvoiceGenerateResult | null>(null)
const expandedId = ref<string | null>(null)
const statusUpdatingId = ref<string | null>(null)
const pendingStatus = ref<{ invoice: TuitionInvoice; status: 'issued' | 'void' } | null>(null)
const pendingGenerate = ref(false)
const issueNoInput = ref('')
const issueNoEdited = ref(false)
const issueNoError = ref('')
const issueRemark = ref('')
const issueStaff = ref('')
const manualInvoiceOpen = ref(false)
const editingInvoice = ref<TuitionInvoice | null>(null)
const creditFromInvoice = ref<TuitionInvoice | null>(null)
const pendingRemove = ref<TuitionInvoice | null>(null)
const locations = ref<LocationItem[]>([])

const LOCATION_FILTER_KEY = props.variant === 'credit'
  ? 'tuition-credit-note-location'
  : 'tuition-invoice-location'
const pendingPrint = ref<TuitionInvoice | null>(null)
const printPayableTo = ref('')
const printPayeeName = ref('')
const createdCreditNote = ref(false)
const locationId = ref<string | null>(localStorage.getItem(LOCATION_FILTER_KEY))

const searchQuery = ref('')
const statusFilter = ref<'all' | TuitionInvoiceStatus>('all')
const clientId = ref<string | null>(null)
const clientSearch = ref('')
const clientUnits = ref<Unit[]>([])
const collectibleOnly = ref(false)
const dateFrom = ref('')
const dateTo = ref('')
const allDates = ref(false)
const billMonth = ref('')
const showBillingHelp = ref(false)
const invoiceSort = reactive<CancellableTableSort<InvoiceSortKey>>({ key: null, dir: 1 })

const issueStaffUnits = ref<Unit[]>([])
const issueStaffLoaded = ref(false)
const issueStaffLocationId = ref<string | null>(null)

useAutoClearAlerts(loadError)
useAutoClearAlerts(generateError)
useAutoClearAlerts(generateSuccess)

const issueStaffOptions = computed(() => issueStaffUnits.value.map(u => u.full_name))

const scopedInvoices = computed(() =>
  isCreditPage.value
    ? invoices.value.filter(isCreditInvoice)
    : invoices.value.filter(isChargeInvoice),
)

const listFilterBase = computed(() => ({
  status: 'all' as const,
  query: searchQuery.value,
  unitId: clientId.value,
}))

const searchScopedInvoices = computed(() =>
  isCreditPage.value
    ? filterCreditNoteInvoices(invoices.value, listFilterBase.value)
    : filterChargeInvoices(invoices.value, listFilterBase.value),
)

const filteredInvoices = computed(() => {
  const opts = {
    status: statusFilter.value,
    query: searchQuery.value,
    unitId: clientId.value,
    collectibleOnly: collectibleOnly.value,
  }

  return isCreditPage.value
    ? filterCreditNoteInvoices(invoices.value, opts)
    : filterChargeInvoices(invoices.value, opts)
})

const chipTotals = computed(() => invoiceStatusTotals(searchScopedInvoices.value))
const statusTotals = computed(() => invoiceStatusTotals(filteredInvoices.value))

const collectibleTotal = computed(
  () => mergeCurrencyTotals(statusTotals.value.draft.amount, statusTotals.value.issued.amount),
)

const invoiceAmountTotal = computed(
  () => mergeCurrencyTotals(
    statusTotals.value.draft.amount,
    statusTotals.value.issued.amount,
    statusTotals.value.paid.amount,
  ),
)

const isDebitNote = computed(() => brand.value.invoicePrintTemplate === 'debit-note')

const refundTotal = computed(
  () => mergeCurrencyTotals(
    statusTotals.value.draft.amount,
    statusTotals.value.issued.amount,
    statusTotals.value.paid.amount,
  ),
)

const statusCounts = computed<Record<string, number>>(() => ({
  all: searchScopedInvoices.value.length,
  draft: chipTotals.value.draft.count,
  issued: chipTotals.value.issued.count,
  paid: chipTotals.value.paid.count,
  void: chipTotals.value.void.count,
}))

function invoiceSortValue(invoice: TuitionInvoice, key: InvoiceSortKey): SortValue {
  if (key === 'student')
    return invoiceStudentLabel(invoice)
  if (key === 'no')
    return invoice.invoice_no
  if (key === 'staff')
    return invoiceOpenedBy(invoice) || null
  if (key === 'classes')
    return classPreview(invoice)

  return Number(invoice.total)
}

const sortedInvoices = computed(() => {
  const key = invoiceSort.key
  if (!key)
    return filteredInvoices.value

  return [...filteredInvoices.value].sort(
    (a, b) => compareSortValues(invoiceSortValue(a, key), invoiceSortValue(b, key)) * invoiceSort.dir,
  )
})

const pagedInvoices = computed(() => {
  const start = (page.value - 1) * pageSize.value

  return sortedInvoices.value.slice(start, start + pageSize.value)
})

// Invoice id → invoice_no of the earliest sibling bill for the same
// student+month. Marks supplementary drafts (補單) in the bills table.
const supplementOf = computed(() => {
  const groups = new Map<string, TuitionInvoice[]>()
  for (const invoice of invoices.value) {
    if (invoice.kind !== 'tuition' || invoice.status === 'void' || !invoice.unit_id)
      continue
    const key = `${invoice.unit_id}|${invoice.period_start}`
    const group = groups.get(key) ?? []

    group.push(invoice)
    groups.set(key, group)
  }

  const map = new Map<string, string | null>()
  for (const group of groups.values()) {
    if (group.length < 2)
      continue
    const sorted = [...group].sort((a, b) => a.created_at.localeCompare(b.created_at))
    const first = sorted[0]
    for (const invoice of sorted.slice(1))
      map.set(invoice.id, first.invoice_no)
  }

  return map
})

function onInvoiceSort(key: InvoiceSortKey) {
  cycleSort(invoiceSort, key)
  resetPage()
  expandedId.value = null
}

const billsCaption = computed(() =>
  pagedListCaption(pagedInvoices.value.length, isCreditPage.value ? 'credit note' : 'bill'),
)

const parsedBillMonth = computed(() => {
  const ym = isCpa.value ? billMonth.value : yearMonth.value
  if (!ym || !/^\d{4}-\d{2}$/.test(ym))
    return null
  const [year, month] = ym.split('-').map(Number)
  if (month < 1 || month > 12)
    return null

  return { year, month }
})

const allMonths = computed(() => isCpa.value ? allDates.value : !parsedYearMonth.value)
const allLocations = computed(() => !locationId.value)
const generateMonthReady = computed(() => Boolean(parsedBillMonth.value))
const cpaDateReady = computed(() => allDates.value || Boolean(dateFrom.value && dateTo.value))

const locationOptions = computed(() =>
  locations.value
    .filter(location => location.is_active)
    .map(location => ({
      value: location.id,
      title: locationTitle(location),
    })),
)

const locationSelectItems = computed(() => [
  { value: 'all', title: t('All locations') },
  ...locationOptions.value,
])

const locationFilter = computed({
  get: () => locationId.value ?? 'all',
  set: (value: string | null) => {
    locationId.value = !value || value === 'all' ? null : value
  },
})

const locationLabel = computed(() => {
  if (!locationId.value)
    return t('All locations')

  return locationOptions.value.find(item => item.value === locationId.value)?.title ?? t('All locations')
})

const dateScopeLabel = computed(() => {
  if (!isCpa.value)
    return parsedYearMonth.value ? monthLabel.value : 'All months'
  if (allDates.value)
    return 'All dates'
  if (dateFrom.value && dateTo.value)
    return `${dateFrom.value} – ${dateTo.value}`

  return 'Pick a date range'
})

const scopeLabel = computed(() => `${dateScopeLabel.value} · ${locationLabel.value}`)

/** Stat cards keep the month or date range. The team name stays in the page subtitle and the team filter. */
const cardScope = computed(() => dateScopeLabel.value)

const defaultManualMonthLabel = computed(() => {
  const parsed = parsedBillMonth.value
  if (!parsed)
    return ''

  return invoiceMonthLabel(`${parsed.year}-${String(parsed.month).padStart(2, '0')}-01`)
})

const clientOptions = computed(() =>
  clientUnits.value.map(unit => ({
    value: unit.id,
    title: `${unit.code} · ${unit.full_name}`,
  })),
)

const statCards = computed(() => isCreditPage.value
  ? [
      {
        label: 'Credits',
        value: formatMoneyByCurrency(refundTotal.value),
        hint: `${statusTotals.value.issued.count} issued · ${statusTotals.value.paid.count} paid`,
        icon: 'ri-refund-2-line',
        color: 'secondary',
        clickable: true,
      },
      {
        label: 'Issued',
        value: formatMoneyByCurrency(statusTotals.value.issued.amount),
        hint: `${statusTotals.value.issued.count} credit note${statusTotals.value.issued.count === 1 ? '' : 's'}`,
        icon: 'ri-file-check-line',
        color: 'info',
      },
      {
        label: 'Drafts',
        value: String(statusTotals.value.draft.count),
        hint: formatMoneyByCurrency(statusTotals.value.draft.amount),
        icon: 'ri-draft-line',
        color: 'warning',
      },
      {
        label: 'Credit notes',
        value: String(filteredInvoices.value.length),
        hint: statusTotals.value.void.count
          ? `${statusTotals.value.void.count} cancelled`
          : cardScope.value,
        icon: 'ri-file-list-3-line',
        color: 'info',
        clickable: true,
      },
    ]
  : isDebitNote.value
    ? [
        {
          label: 'Bills',
          value: String(filteredInvoices.value.length),
          hint: statusTotals.value.void.count
            ? `${statusTotals.value.void.count} cancelled`
            : cardScope.value,
          icon: 'ri-file-list-3-line',
          color: 'info',
          clickable: true,
        },
        {
          label: 'Invoice amount',
          value: formatMoneyByCurrency(invoiceAmountTotal.value),
          hint: statusTotals.value.void.count
            ? `${statusTotals.value.void.count} cancelled excluded`
            : cardScope.value,
          icon: 'ri-money-dollar-circle-line',
          color: 'secondary',
          clickable: true,
        },
        {
          label: 'Paid',
          value: formatMoneyByCurrency(statusTotals.value.paid.amount),
          hint: `${statusTotals.value.paid.count} paid`,
          icon: 'ri-checkbox-circle-line',
          color: 'success',
          clickable: true,
          selected: !collectibleOnly.value && statusFilter.value === 'paid',
        },
        {
          label: 'To collect',
          value: formatMoneyByCurrency(collectibleTotal.value),
          hint: `${statusTotals.value.draft.count} draft · ${statusTotals.value.issued.count} issued`,
          icon: 'ri-wallet-3-line',
          color: 'primary',
          clickable: true,
          selected: collectibleOnly.value,
        },
      ]
    : [
        {
          label: 'To collect',
          value: formatMoneyByCurrency(collectibleTotal.value),
          hint: `${statusTotals.value.draft.count} draft · ${statusTotals.value.issued.count} issued`,
          icon: 'ri-wallet-3-line',
          color: 'primary',
          clickable: true,
          selected: collectibleOnly.value,
        },
        {
          label: 'Paid',
          value: formatMoneyByCurrency(statusTotals.value.paid.amount),
          hint: `${statusTotals.value.paid.count} paid`,
          icon: 'ri-checkbox-circle-line',
          color: 'success',
          clickable: true,
          selected: !collectibleOnly.value && statusFilter.value === 'paid',
        },
        {
          label: 'Drafts',
          value: String(statusTotals.value.draft.count),
          hint: formatMoneyByCurrency(statusTotals.value.draft.amount),
          icon: 'ri-draft-line',
          color: 'warning',
        },
        {
          label: 'Bills',
          value: String(filteredInvoices.value.length),
          hint: statusTotals.value.void.count
            ? `${statusTotals.value.void.count} cancelled — not in to collect`
            : cardScope.value,
          icon: 'ri-file-list-3-line',
          color: 'info',
          clickable: true,
        },
      ])

async function loadClients() {
  try {
    clientUnits.value = await listAllUnits({
      unit_type: 'student',
      scan_location_id: locationId.value ?? undefined,
    })
    if (clientId.value && !clientUnits.value.some(unit => unit.id === clientId.value)) {
      clientId.value = null
      clientSearch.value = ''
    }
  }
  catch (e) {
    clientUnits.value = []
    loadError.value = formatApiError(e, 'Could not load clients.')
  }
}

async function loadInvoices() {
  if (isCpa.value && !cpaDateReady.value) {
    invoices.value = []
    loading.value = false

    return
  }

  loading.value = true
  loadError.value = ''
  try {
    const period = !isCpa.value && parsedYearMonth.value
      ? { year: parsedYearMonth.value.year, month: parsedYearMonth.value.month }
      : {}

    const dates = isCpa.value && !allDates.value
      ? { date_from: dateFrom.value, date_to: dateTo.value }
      : {}

    const result = await listAllTuitionInvoices({
      ...period,
      ...dates,
      location_id: locationId.value ?? undefined,
    })

    invoices.value = result.items
  }
  catch (e) {
    loadError.value = formatApiError(e, 'Could not load invoices.')
  }
  finally {
    loading.value = false
  }
}

function askGenerate() {
  if (!parsedBillMonth.value)
    return
  pendingGenerate.value = true
}

async function confirmGenerate() {
  await generate()
  pendingGenerate.value = false
}

const creditReasonText: Record<string, string> = {
  enrollment_cancelled: 'class cancelled after billing',
  enrollment_ended: 'left class before this month',
  sku_inactive: 'class is inactive',
  unit_inactive: 'student inactive',
  not_billable: 'no longer billable',
}

function creditStatusLabel(status: string): string {
  return invoiceStatusLabel[status as TuitionInvoiceStatus] ?? status
}

function leftoverSummary(result: TuitionInvoiceGenerateResult): string {
  const leftover = result.leftover_unbilled ?? 0
  if (leftover <= 0)
    return ''

  const samples = (result.leftover_purchases ?? [])
    .slice(0, 5)
    .map(p => `${p.unit_code || ''} ${p.unit_name || t('student')} — ${p.sku_code ?? ''} · ${p.purchased_at} · qty ${p.purchased_quantity}`)
    .join(', ')

  return ` ${leftover} older unbilled session package${leftover === 1 ? '' : 's'} skipped — generate that month first${samples ? ` (${samples})` : ''}.`
}

async function generate() {
  if (!parsedBillMonth.value)
    return

  generating.value = true
  generateError.value = ''
  generateSuccess.value = ''
  generateResult.value = null
  try {
    const result = await generateTuitionInvoices(
      parsedBillMonth.value.year,
      parsedBillMonth.value.month,
      locationId.value,
    )

    const summary = `Created ${result.created}, updated ${result.updated}, skipped ${result.skipped}, deleted ${result.deleted ?? 0}.`

    const hasExtras = (result.supplements?.length ?? 0) > 0
      || (result.needs_credit_note?.length ?? 0) > 0

    if (hasExtras) {
      // Supplements / credit-note warnings must stay until dismissed.
      generateResult.value = result
    }
    else {
      generateSuccess.value = summary + leftoverSummary(result)
    }
    await loadInvoices()
  }
  catch (e) {
    generateError.value = formatApiError(e, 'Could not generate invoices.')
  }
  finally {
    generating.value = false
  }
}

async function setStatus(
  invoice: TuitionInvoice,
  status: 'issued' | 'void',
  invoiceNo?: string,
  notes?: string | null,
  issuerName?: string,
): Promise<TuitionInvoice | null> {
  statusUpdatingId.value = invoice.id
  generateError.value = ''
  try {
    const updated = await updateTuitionInvoice(invoice.id, {
      status,
      ...(status === 'issued' ? { invoice_no: invoiceNo ?? null } : {}),
      ...(notes !== undefined ? { notes } : {}),
      ...(issuerName !== undefined ? { staff_name: issuerName || null } : {}),
    })

    const idx = invoices.value.findIndex(row => row.id === invoice.id)
    if (idx !== -1)
      invoices.value[idx] = updated
    pendingStatus.value = null

    return updated
  }
  catch (e) {
    generateError.value = formatApiError(e, 'Could not update invoice.')

    return null
  }
  finally {
    statusUpdatingId.value = null
  }
}

async function loadIssueStaff() {
  const locId = pendingStatus.value?.invoice.location_id ?? locationId.value
  if (issueStaffLoaded.value && issueStaffLocationId.value === locId)
    return
  try {
    issueStaffUnits.value = await listAllUnits({
      unit_type: 'staff',
      scan_location_id: locId ?? undefined,
    })
    issueStaffLocationId.value = locId
    issueStaffLoaded.value = true
  }
  catch (e) {
    issueStaffUnits.value = []
    generateError.value = formatApiError(e, 'Could not load staff names. Type who opened this bill.')
  }
}

async function suggestIssueNo() {
  try {
    const locId = pendingStatus.value?.invoice.location_id ?? locationId.value
    if (!locId)
      return
    const next = await getNextInvoiceNo(locId, isCreditPage.value ? 'credit' : 'invoice')
    if (pendingStatus.value?.status === 'issued' && !issueNoInput.value.trim())
      issueNoInput.value = next
  }
  catch (e) {
    issueNoError.value = formatApiError(e, 'Could not suggest the next invoice number. Enter it yourself.')
  }
}

function goMarkPaid(invoice: TuitionInvoice) {
  router.push({
    path: '/attendance/receipts/new',
    query: {
      invoice_id: invoice.id,
      location_id: invoice.location_id,
      ...(invoice.unit_id ? { unit_id: invoice.unit_id } : {}),
    },
  })
}

function openManualInvoice() {
  editingInvoice.value = null
  creditFromInvoice.value = null
  manualInvoiceOpen.value = true
}

function openEditInvoice(invoice: TuitionInvoice) {
  creditFromInvoice.value = null
  editingInvoice.value = invoice
  manualInvoiceOpen.value = true
}

function openCreditNote(invoice: TuitionInvoice) {
  editingInvoice.value = null
  creditFromInvoice.value = invoice
  createdCreditNote.value = true
  manualInvoiceOpen.value = true
}

function onManualCreated() {
  const openedCredit = createdCreditNote.value || isCreditPage.value
  createdCreditNote.value = false
  closeManualInvoice()
  loadInvoices()
  if (openedCredit && !isCreditPage.value)
    router.push('/attendance/credit-notes')
}

function closeManualInvoice() {
  manualInvoiceOpen.value = false
  editingInvoice.value = null
  creditFromInvoice.value = null
}

async function confirmRemoveCancelled() {
  const invoice = pendingRemove.value
  if (!invoice)
    return
  statusUpdatingId.value = invoice.id
  generateError.value = ''
  try {
    await deleteTuitionInvoice(invoice.id)
    invoices.value = invoices.value.filter(row => row.id !== invoice.id)
    pendingRemove.value = null
  }
  catch (e) {
    generateError.value = formatApiError(e, 'Could not remove this cancelled bill.')
  }
  finally {
    statusUpdatingId.value = null
  }
}

function askStatus(invoice: TuitionInvoice, status: 'issued' | 'void') {
  issueNoInput.value = status === 'issued' ? (invoice.invoice_no ?? '') : ''
  issueNoEdited.value = status === 'issued' && invoice.invoice_no != null
  issueNoError.value = ''
  issueRemark.value = invoice.notes ?? ''
  issueStaff.value = invoice.staff_name ?? ''
  pendingStatus.value = { invoice, status }
  if (status === 'issued') {
    loadIssueStaff()
    if (!invoice.invoice_no)
      suggestIssueNo()
  }
}

function locationName(id: string): string {
  const location = locations.value.find(item => item.id === id)

  return location ? locationTitle(location) : ''
}

async function printOptionsFor(
  invoice: TuitionInvoice,
  names?: { payableTo?: string; payeeName?: string },
  choice?: TuitionInvoicePrintChoice,
) {
  const location = locations.value.find(l => l.id === invoice.location_id)

  const layout = choice?.layout ?? (brand.value.invoicePrintTemplate === 'debit-note' ? 'drj' : undefined)

  const stationery = (layout
    ? debitNoteFirmLocation(locations.value, layout)
    : undefined) ?? location

  const team = stationery && brand.value.invoicePrintTemplate === 'debit-note'
    ? debitNoteTeamCopy(stationery)
    : null

  const billTeam = location && brand.value.invoicePrintTemplate === 'debit-note'
    ? debitNoteTeamCopy(location)
    : null

  let billTo = ''

  let attn = ''

  if (brand.value.invoicePrintTemplate === 'debit-note' && invoice.unit_id) {
    try {
      const unit = await getUnit(invoice.unit_id)

      billTo = (unit.address ?? '').trim()
      attn = debitNoteAttn(unit)
    }
    catch {
      billTo = ''
    }
  }

  const logoLocation = layout === 'abc' || layout === 'ecpa' ? stationery : location

  return {
    logoUrl: await resolvePrintLogoUrl(logoLocation?.icon_url || logoLocation?.main_photo_url || ''),
    ...debitNotePrintFields(team, layout === 'abc' ? billTeam : undefined),
    debitNoteTemplate: choice?.layout,
    attn: attn || undefined,
    billTo: billTo || undefined,
    header: location ? invoicePrintHeaderFromLocation(location) : undefined,
    payableTo: names?.payableTo,
    payeeName: names?.payeeName,
    template: brand.value.invoicePrintTemplate,
    printVersion: choice?.version,
  }
}

watch(locationId, id => {
  if (id)
    localStorage.setItem(LOCATION_FILTER_KEY, id)
  else
    localStorage.removeItem(LOCATION_FILTER_KEY)
  resetPage()
  expandedId.value = null
  loadClients()
  loadInvoices()
})

async function loadLocations() {
  try {
    locations.value = await listLocations({ page_size: 200 })
    if (!locationOptions.value.some(l => l.value === locationId.value))
      locationId.value = null
  }
  catch (e) {
    locations.value = []
    loadError.value = formatApiError(e, 'Could not load locations. Campus filter and print headers may be incomplete.')
  }
}

async function printWithNames(
  invoice: TuitionInvoice,
  names?: { payableTo?: string; payeeName?: string },
  choice?: TuitionInvoicePrintChoice,
) {
  const printWindow = openTuitionInvoicePrintPlaceholder()

  await printTuitionInvoice(
    printWindow,
    tuitionInvoicePrintData(invoice, await printOptionsFor(invoice, names, choice)),
  )
}

const versionInvoice = ref<TuitionInvoice | null>(null)
const versionDialogOpen = ref(false)
const versionLayout = ref<TuitionInvoicePrintLayout>('drj')

// Runs inside the version button's click, so the print window may open here.
function printWithVersion(choice: TuitionInvoicePrintChoice) {
  const invoice = versionInvoice.value

  versionInvoice.value = null
  if (!invoice)
    return

  printWithNames(invoice, undefined, choice).catch(e => {
    generateError.value = formatApiError(e, 'Could not open print window.')
  })
}

function printInvoice(invoice: TuitionInvoice) {
  if (isCreditPage.value || isCreditInvoice(invoice)) {
    pendingPrint.value = invoice
    printPayableTo.value = invoice.payable_to_name ?? ''
    printPayeeName.value = invoice.payee_name ?? ''

    return
  }

  if (brand.value.invoicePrintTemplate === 'debit-note') {
    const location = locations.value.find(item => item.id === invoice.location_id)

    versionInvoice.value = invoice
    versionLayout.value = debitNotePrintLayout(locations.value, location)
    versionDialogOpen.value = true

    return
  }

  printWithNames(invoice).catch(e => {
    generateError.value = formatApiError(e, 'Could not open print window.')
  })
}

async function confirmPrintCredit() {
  const invoice = pendingPrint.value
  if (!invoice)
    return

  const payableTo = printPayableTo.value.trim()
  const payeeName = printPayeeName.value.trim()

  try {
    const namesChanged = payableTo !== (invoice.payable_to_name ?? '')
      || payeeName !== (invoice.payee_name ?? '')
    if (namesChanged)
      await updateTuitionInvoice(invoice.id, {
        payable_to_name: payableTo || null,
        payee_name: payeeName || null,
      })

    await printWithNames(invoice, { payableTo, payeeName })
    pendingPrint.value = null
    if (namesChanged)
      await loadInvoices()
  }
  catch (e) {
    generateError.value = formatApiError(e, 'Could not open print window.')
  }
}

async function confirmPendingStatus() {
  const pending = pendingStatus.value
  if (!pending)
    return

  const invoiceNo = issueNoEdited.value ? issueNoInput.value.trim() : ''

  let printWindow: Window | null = null
  if (pending.status === 'issued') {
    try {
      printWindow = openTuitionInvoicePrintPlaceholder()
    }
    catch (e) {
      generateError.value = formatApiError(e, 'Could not open print window.')

      return
    }
  }

  const remark = (issueRemark.value ?? '').trim()

  const updated = await setStatus(
    pending.invoice,
    pending.status,
    invoiceNo || undefined,
    pending.status === 'issued' ? remark || null : undefined,
    pending.status === 'issued' ? issueStaff.value.trim() : undefined,
  )

  if (!updated) {
    printWindow?.close()

    return
  }
  if (printWindow) {
    await printTuitionInvoice(
      printWindow,
      tuitionInvoicePrintData(updated, await printOptionsFor(updated)),
    )
  }
}

const statusConfirmTitle = computed(() => {
  const status = pendingStatus.value?.status
  if (status === 'issued')
    return 'Issue this bill?'
  if (status === 'void')
    return 'Cancel this bill?'

  return 'Update invoice?'
})

const statusConfirmLabel = computed(() => {
  const status = pendingStatus.value?.status
  if (status === 'issued')
    return 'Issue bill'
  if (status === 'void')
    return 'Cancel bill'

  return 'Confirm'
})

const statusConfirmCancelLabel = computed(() =>
  pendingStatus.value?.status === 'void' ? 'Keep bill' : 'Cancel',
)

const statusConfirmColor = computed(() => pendingStatus.value?.status === 'void' ? 'error' : 'primary')

const statusConfirmMaxWidth = computed(() =>
  pendingStatus.value?.status === 'issued' ? 520 : 420,
)

function toggleExpand(id: string) {
  expandedId.value = expandedId.value === id ? null : id
}

function onInvoiceRowKeydown(event: KeyboardEvent, invoiceId: string) {
  if (event.key === 'Enter' || event.key === ' ') {
    event.preventDefault()
    toggleExpand(invoiceId)
  }
}

const hasActiveFilters = computed(
  () => Boolean(searchQuery.value.trim()) || statusFilter.value !== 'all' || Boolean(clientId.value) || collectibleOnly.value,
)

function clearFilters() {
  searchQuery.value = ''
  statusFilter.value = 'all'
  clientId.value = null
  clientSearch.value = ''
  collectibleOnly.value = false
}

function onStatusFilter(value: 'all' | TuitionInvoiceStatus | null) {
  if (value)
    statusFilter.value = value
  collectibleOnly.value = false
}

function toggleToCollect() {
  collectibleOnly.value = !collectibleOnly.value
  if (collectibleOnly.value)
    statusFilter.value = 'all'
}

function togglePaid() {
  collectibleOnly.value = false
  statusFilter.value = statusFilter.value === 'paid' ? 'all' : 'paid'
}

function showAllBills() {
  collectibleOnly.value = false
  statusFilter.value = 'all'
}

function onStatSelect(label: string) {
  if (label === 'To collect')
    toggleToCollect()
  else if (label === 'Paid')
    togglePaid()
  else if (label === 'Bills' || label === 'Invoice amount' || label === 'Credit notes' || label === 'Credits')
    showAllBills()
}

function thisMonthRange(): [string, string] {
  const now = new Date()
  const start = new Date(now.getFullYear(), now.getMonth(), 1)
  const end = new Date(now.getFullYear(), now.getMonth() + 1, 0)

  return [toIsoDate(start), toIsoDate(end)]
}

function applyAllDates() {
  allDates.value = true
  dateFrom.value = ''
  dateTo.value = ''
}

function exportInvoices() {
  if (!filteredInvoices.value.length)
    return

  const csv = buildInvoiceListCsv(sortedInvoices.value, {
    credit: isCreditPage.value,
    locationName,
  })

  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')

  const stamp = isCpa.value
    ? (allDates.value ? 'all-dates' : `${dateFrom.value}_${dateTo.value}`)
    : (yearMonth.value || 'all-months')

  link.href = url
  link.download = `${isCreditPage.value ? 'credit-notes' : 'invoices'}_${stamp}.csv`
  link.click()
  URL.revokeObjectURL(url)
}

watch(filteredInvoices, list => {
  totalCount.value = list.length
  if (page.value > totalPages.value)
    page.value = totalPages.value
}, { immediate: true })

watch([searchQuery, statusFilter, clientId, collectibleOnly], () => {
  resetPage()
  expandedId.value = null
})

watch(page, () => {
  expandedId.value = null
})

function showAllMonths() {
  if (yearMonth.value)
    yearMonth.value = ''
}

onMounted(async () => {
  if (!(await ensureAccess({ requireAdmin: false })))
    return
  loadLocations()
  loadClients()
  if (isCpa.value) {
    const [start, end] = thisMonthRange()

    dateFrom.value = start
    dateTo.value = end
    allDates.value = false
    if (!billMonth.value) {
      const [year, month] = start.split('-')

      billMonth.value = `${year}-${month}`
    }
    await loadInvoices()

    return
  }
  if (!yearMonth.value)
    toCurrentMonth()
  else
    await loadInvoices()
})

watch(yearMonth, () => {
  if (isCpa.value)
    return
  generateSuccess.value = ''
  generateResult.value = null
  expandedId.value = null
  resetPage()
  loadInvoices()
})

watch([dateFrom, dateTo], () => {
  if (!isCpa.value)
    return
  if (dateFrom.value || dateTo.value)
    allDates.value = false
  generateSuccess.value = ''
  generateResult.value = null
  expandedId.value = null
  resetPage()
  loadInvoices()
})

watch(allDates, value => {
  if (!isCpa.value || !value)
    return
  generateSuccess.value = ''
  generateResult.value = null
  expandedId.value = null
  resetPage()
  loadInvoices()
})
</script>

<template>
  <VContainer>
    <VRow
      class="mb-2"
      align="center"
    >
      <VCol>
        <div class="text-h5 font-weight-medium invoice-page-title">
          {{ isCreditPage ? 'Credit notes' : t('Tuition invoices') }}
        </div>
        <div class="text-body-2 text-medium-emphasis">
          {{ scopeLabel }}
          <span v-if="filteredInvoices.length">
            · {{ filteredInvoices.length }}
            {{ isCreditPage ? `credit note${filteredInvoices.length === 1 ? '' : 's'}` : `bill${filteredInvoices.length === 1 ? '' : 's'}` }}
            · {{ isCreditPage ? formatMoneyByCurrency(refundTotal) : `${formatMoneyByCurrency(collectibleTotal)} to collect` }}
          </span>
        </div>
      </VCol>
      <VCol
        cols="12"
        md="auto"
        class="d-flex flex-wrap align-center gap-2 justify-md-end"
      >
        <template v-if="isCpa">
          <VTextField
            v-model="dateFrom"
            label="From"
            type="date"
            density="compact"
            hide-details
            autocomplete="off"
            style="max-width: 170px;"
          />
          <VTextField
            v-model="dateTo"
            label="To"
            type="date"
            density="compact"
            hide-details
            autocomplete="off"
            style="max-width: 170px;"
          />
        </template>
        <template v-else>
          <VBtn
            icon
            variant="tonal"
            size="small"
            aria-label="Previous month"
            :disabled="allMonths"
            @click="changeMonth(-1)"
          >
            <VIcon aria-hidden="true">
              ri-arrow-left-s-line
            </VIcon>
          </VBtn>
          <VTextField
            v-model="yearMonth"
            label="Month"
            type="month"
            density="compact"
            hide-details
            autocomplete="off"
            style="max-width: 180px;"
          />
          <VBtn
            icon
            variant="tonal"
            size="small"
            aria-label="Next month"
            :disabled="allMonths"
            @click="changeMonth(1)"
          >
            <VIcon aria-hidden="true">
              ri-arrow-right-s-line
            </VIcon>
          </VBtn>
          <VBtn
            :variant="allMonths ? 'flat' : 'tonal'"
            :color="allMonths ? 'primary' : undefined"
            :prepend-icon="allMonths ? 'ri-check-line' : 'ri-calendar-line'"
            @click="showAllMonths"
          >
            All months
          </VBtn>
        </template>
      </VCol>
    </VRow>

    <div
      v-if="isCpa"
      class="d-flex flex-wrap align-center gap-2 mb-4"
    >
      <DateRangePresets
        v-model:from="dateFrom"
        v-model:to="dateTo"
      />
      <VChip
        size="small"
        :color="allDates ? 'primary' : undefined"
        :variant="allDates ? 'flat' : 'tonal'"
        @click="applyAllDates"
      >
        All dates
      </VChip>
    </div>

    <VCard class="mb-4">
      <VCardText class="pa-4">
        <div class="invoice-actions">
          <VBtn
            v-if="!isCreditPage"
            color="primary"
            prepend-icon="ri-magic-line"
            :loading="generating"
            :disabled="!generateMonthReady"
            :title="generateMonthReady ? undefined : 'Pick a month to generate bills'"
            @click="askGenerate"
          >
            Generate
          </VBtn>
          <VTextField
            v-if="!isCreditPage && isCpa"
            v-model="billMonth"
            label="Bill month"
            type="month"
            density="compact"
            hide-details
            autocomplete="off"
            style="max-width: 180px;"
          />
          <VBtn
            variant="tonal"
            prepend-icon="ri-file-add-line"
            @click="openManualInvoice"
          >
            {{ isCreditPage ? 'New credit note' : 'Manual invoice' }}
          </VBtn>
          <VSpacer />
          <VBtn
            variant="tonal"
            prepend-icon="ri-download-line"
            :disabled="!filteredInvoices.length"
            @click="exportInvoices"
          >
            Export
          </VBtn>
          <VBtn
            variant="tonal"
            color="primary"
            prepend-icon="ri-refresh-line"
            :loading="loading"
            @click="loadInvoices"
          >
            Refresh
          </VBtn>
        </div>

        <div class="invoice-filters">
          <VSelect
            v-model="locationFilter"
            :items="locationSelectItems"
            item-title="title"
            item-value="value"
            :label="t('Location')"
            prepend-inner-icon="ri-building-line"
            density="compact"
            hide-details
            autocomplete="off"
            class="invoice-filter-location"
          />
          <VAutocomplete
            v-model="clientId"
            v-model:search="clientSearch"
            :items="clientOptions"
            item-title="title"
            item-value="value"
            :label="t('Student')"
            placeholder="Code or name"
            prepend-inner-icon="ri-user-line"
            density="compact"
            hide-details
            clearable
            autocomplete="off"
            class="invoice-filter-client"
            @click:clear="clientSearch = ''"
          />
          <VTextField
            v-model="searchQuery"
            label="Search"
            :placeholder="t('Student, staff, invoice no., class…')"
            prepend-inner-icon="ri-search-line"
            density="compact"
            hide-details
            clearable
            autocomplete="off"
            spellcheck="false"
            class="invoice-filter-search"
          />
        </div>

        <div class="invoice-status-row">
          <div class="filter-chip-block">
            <span class="text-caption text-medium-emphasis">Status</span>
            <VChipGroup
              :model-value="collectibleOnly ? undefined : statusFilter"
              :mandatory="!collectibleOnly"
              selected-class="text-primary"
              @update:model-value="onStatusFilter"
            >
              <VChip
                v-for="chip in invoiceStatusFilters"
                :key="chip.value"
                :value="chip.value"
                size="small"
                variant="outlined"
                filter
                class="text-no-wrap"
                :color="chip.value === 'all' ? undefined : invoiceStatusColor[chip.value]"
              >
                {{ chip.title }} ({{ statusCounts[chip.value] ?? 0 }})
              </VChip>
            </VChipGroup>
          </div>
          <VBtn
            v-if="hasActiveFilters"
            size="small"
            variant="text"
            prepend-icon="ri-filter-off-line"
            @click="clearFilters"
          >
            Reset
          </VBtn>
        </div>
      </VCardText>
    </VCard>

    <VAlert
      v-if="loadError"
      type="error"
      variant="tonal"
      class="mb-4"
      closable
      role="alert"
      @click:close="loadError = ''"
    >
      {{ loadError }}
    </VAlert>
    <VAlert
      v-if="generateError"
      type="error"
      variant="tonal"
      class="mb-4"
      closable
      role="alert"
      @click:close="generateError = ''"
    >
      {{ generateError }}
    </VAlert>
    <VAlert
      v-if="generateSuccess"
      type="success"
      variant="tonal"
      class="mb-4"
      closable
      role="status"
      aria-live="polite"
      @click:close="generateSuccess = ''"
    >
      {{ generateSuccess }}
    </VAlert>
    <VAlert
      v-if="generateResult"
      :type="generateResult.needs_credit_note?.length ? 'warning' : 'success'"
      variant="tonal"
      class="mb-4"
      closable
      role="status"
      aria-live="polite"
      @click:close="generateResult = null"
    >
      <div>
        Created {{ generateResult.created }}, updated {{ generateResult.updated }},
        skipped {{ generateResult.skipped }}, deleted {{ generateResult.deleted ?? 0 }}.
      </div>
      <div
        v-if="(generateResult.leftover_unbilled ?? 0) > 0"
        class="mt-1"
      >
        {{ generateResult.leftover_unbilled }} older unbilled session
        package{{ generateResult.leftover_unbilled === 1 ? '' : 's' }} skipped —
        generate that month first.
        <ul class="ps-4 mb-0">
          <li
            v-for="(p, i) in (generateResult.leftover_purchases ?? []).slice(0, 5)"
            :key="`leftover-${i}`"
          >
            {{ p.unit_code }} {{ p.unit_name }} — {{ p.sku_code }} · {{ p.purchased_at }} · qty {{ p.purchased_quantity }}
          </li>
        </ul>
      </div>
      <div
        v-if="generateResult.supplements?.length"
        class="mt-2"
      >
        <div class="font-weight-medium">
          補單 Supplementary drafts ({{ generateResult.supplements.length }})
        </div>
        <div
          v-for="s in generateResult.supplements"
          :key="s.unit_id"
          class="mt-1"
        >
          <ul class="ps-4 mb-0">
            <li
              v-for="(l, i) in s.lines"
              :key="i"
            >
              {{ s.unit_code }} {{ s.unit_name }} — {{ l.name_zh }}
              {{ Number(l.quantity) }} × {{ formatInvoiceMoney(Number(l.unit_price)) }}
              = {{ formatInvoiceMoney(Number(l.amount)) }}
            </li>
          </ul>
          <div class="text-caption">
            Total {{ formatInvoiceMoney(Number(s.total)) }}
            ({{ s.is_new ? 'new draft' : 'draft updated' }})
            <template v-if="s.prior_invoice_nos.length">
              · earlier bill {{ s.prior_invoice_nos.map(n => `#${n}`).join(' ') }} already issued
            </template>
          </div>
        </div>
      </div>
      <div
        v-if="generateResult.needs_credit_note?.length"
        class="mt-2"
      >
        <div class="font-weight-medium">
          Needs a credit note ({{ generateResult.needs_credit_note.length }})
        </div>
        <ul class="ps-4 mb-0">
          <li
            v-for="(c, i) in generateResult.needs_credit_note"
            :key="`credit-${i}`"
          >
            {{ c.unit_code }} {{ c.unit_name }} — {{ c.name_zh }}
            {{ formatInvoiceMoney(Number(c.amount)) }} on #{{ c.invoice_no }}
            ({{ creditStatusLabel(c.invoice_status) }}) —
            {{ t(creditReasonText[c.reason] ?? c.reason) }}
          </li>
        </ul>
        <div class="text-caption mt-1">
          Issued/paid bills are never changed — open a Manual credit note.
        </div>
      </div>
    </VAlert>

    <StatCards
      v-if="!loading"
      :cards="statCards"
      @select="onStatSelect"
    />

    <InvoiceBillsSection
      v-model:show-billing-help="showBillingHelp"
      :invoices="scopedInvoices"
      :filtered-invoices="filteredInvoices"
      :paged-invoices="pagedInvoices"
      :loading="loading"
      :all-months="allMonths"
      :all-locations="allLocations"
      :date-range="isCpa"
      :bills-caption="billsCaption"
      :expanded-id="expandedId"
      :status-updating-id="statusUpdatingId"
      :location-name="locationName"
      :supplement-of="supplementOf"
      :variant="variant"
      :sort="invoiceSort"
      @sort="onInvoiceSort"
      @toggle-expand="toggleExpand"
      @row-keydown="onInvoiceRowKeydown"
      @print="printInvoice"
      @edit="openEditInvoice"
      @credit="openCreditNote"
      @issue="askStatus($event, 'issued')"
      @pay="goMarkPaid"
      @void="askStatus($event, 'void')"
      @remove="pendingRemove = $event"
      @clear-filters="clearFilters"
    >
      <template #pagination>
        <AttendancePaginationBar
          v-if="!loading && filteredInvoices.length > 0"
          v-model:page="page"
          v-model:page-size="pageSize"
          :total-pages="totalPages"
          :page-size-options="pageSizeOptions"
        />
      </template>
    </InvoiceBillsSection>

    <AttendanceConfirmDialog
      :model-value="pendingStatus != null"
      :title="statusConfirmTitle"
      :confirm-label="statusConfirmLabel"
      :cancel-label="statusConfirmCancelLabel"
      :confirm-color="statusConfirmColor"
      :max-width="statusConfirmMaxWidth"
      :loading="statusUpdatingId === pendingStatus?.invoice.id"
      :error="generateError"
      @update:model-value="value => { if (!value) pendingStatus = null }"
      @confirm="confirmPendingStatus"
      @cancel="pendingStatus = null"
      @clear-error="generateError = ''"
    >
      <template v-if="pendingStatus?.status === 'issued'">
        <p class="text-body-2 mb-4">
          Issuing locks <strong>{{ invoiceStudentLabel(pendingStatus.invoice) }}</strong>
          at <strong>{{ formatInvoiceMoney(Number(pendingStatus.invoice.total), pendingStatus.invoice.currency) }}</strong>.
          Generate will not change this bill after that.
        </p>
        <VTextField
          v-model="issueNoInput"
          label="Invoice no."
          density="compact"
          hide-details
          autocomplete="off"
          spellcheck="false"
          autofocus
          @update:model-value="issueNoEdited = true; issueNoError = ''"
        />
        <div class="text-caption text-medium-emphasis mt-1 mb-4">
          Auto-generated — change only if you need a different number.
        </div>
        <VAlert
          v-if="issueNoError"
          type="error"
          variant="text"
          density="compact"
          class="mb-3"
        >
          {{ issueNoError }}
        </VAlert>
        <VCombobox
          v-model="issueStaff"
          :items="issueStaffOptions"
          label="Tutor"
          density="compact"
          hide-details
          autocomplete="off"
          clearable
        />
        <div class="text-caption text-medium-emphasis mt-1 mb-4">
          Tutor for this bill — for commission. Not printed.
        </div>
        <VTextField
          v-model="issueRemark"
          label="Remark"
          density="compact"
          hide-details
          placeholder="Optional — printed on the invoice"
          autocomplete="off"
          clearable
        />
        <div class="text-caption text-medium-emphasis mt-1">
          The printed invoice opens in a new window after issuing.
        </div>
      </template>
      <template v-else-if="pendingStatus?.status === 'void'">
        <p class="text-body-2 mb-0">
          <strong>{{ invoiceStudentLabel(pendingStatus.invoice) }}</strong>
          will be cancelled. The invoice number is held until you Remove this cancelled bill.
          <template v-if="pendingStatus.invoice.kind === 'manual'">
            Any class package on it can be billed again.
          </template>
          <template v-else>
            {{ INVOICE_CANCEL_GENERATED }}
          </template>
        </p>
      </template>
    </AttendanceConfirmDialog>

    <AttendanceConfirmDialog
      :model-value="pendingGenerate"
      title="Generate bills for this month?"
      confirm-label="Generate"
      confirm-color="primary"
      :loading="generating"
      @update:model-value="value => { if (!value) pendingGenerate = false }"
      @confirm="confirmGenerate"
      @cancel="pendingGenerate = false"
    >
      Replaces drafts for {{ parsedBillMonth ? `${parsedBillMonth.year}-${String(parsedBillMonth.month).padStart(2, '0')}` : 'this month' }}{{ locationId ? ` · ${locationName(locationId) || 'this campus'}` : '' }}. {{ GENERATE_CONFIRM }} Issued and paid bills are left as they are; new classes get a supplementary draft.
    </AttendanceConfirmDialog>

    <AttendanceConfirmDialog
      :model-value="pendingRemove != null"
      title="Remove this cancelled bill?"
      confirm-label="Remove"
      cancel-label="Keep bill"
      confirm-color="error"
      :loading="statusUpdatingId === pendingRemove?.id"
      :error="generateError"
      @update:model-value="value => { if (!value) pendingRemove = null }"
      @confirm="confirmRemoveCancelled"
      @cancel="pendingRemove = null"
      @clear-error="generateError = ''"
    >
      <p class="text-body-2 mb-0">
        {{ REMOVE_CANCELLED_INVOICE }}
      </p>
    </AttendanceConfirmDialog>

    <AttendanceConfirmDialog
      :model-value="pendingPrint != null"
      title="Print credit note"
      confirm-label="Print"
      confirm-color="primary"
      :max-width="480"
      @update:model-value="value => { if (!value) pendingPrint = null }"
      @confirm="confirmPrintCredit"
      @cancel="pendingPrint = null"
    >
      <p class="text-body-2 mb-4">
        These names print on the refund request. Paid by and Supervisor stay blank so they can be signed after printing.
      </p>
      <VTextField
        v-model="printPayableTo"
        label="Payable to name"
        density="compact"
        class="mb-3"
        autocomplete="off"
        autofocus
        @update:model-value="value => { if (!printPayeeName) printPayeeName = value }"
      />
      <VTextField
        v-model="printPayeeName"
        label="Name"
        density="compact"
        autocomplete="off"
      />
    </AttendanceConfirmDialog>

    <InvoiceManualDialog
      v-model="manualInvoiceOpen"
      :default-location-id="locationId"
      :location-options="locationOptions"
      :locations="locations"
      :default-month-label="defaultManualMonthLabel"
      :editing-invoice="editingInvoice"
      :credit-from-invoice="creditFromInvoice"
      :credit-mode="isCreditPage"
      @update:model-value="value => { if (!value) closeManualInvoice() }"
      @created="onManualCreated"
    />

    <InvoicePrintVersionDialog
      v-model="versionDialogOpen"
      :layout="versionLayout"
      @select="printWithVersion"
    />
  </VContainer>
</template>

<style scoped lang="scss">
.invoice-page-title {
  text-wrap: balance;
}

.invoice-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  margin-bottom: 16px;
}

.invoice-filters {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  align-items: center;
  margin-bottom: 16px;
}

.invoice-filter-location {
  width: 220px;
  max-width: 100%;
}

.invoice-filter-client {
  width: 240px;
  max-width: 100%;
}

.invoice-filter-search {
  width: 240px;
  max-width: 100%;
}

.invoice-status-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 16px;
  align-items: center;
}

.filter-chip-block {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 8px;
  align-items: center;
  min-width: 0;
}
</style>
