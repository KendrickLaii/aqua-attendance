<script setup lang="ts">
import type { TuitionInvoice } from '@/api/attendance/tuitionInvoices'
import {
  BILLING_HELP_DONT_ONLY_CANCEL,
  BILLING_HELP_FIX,
  BILLING_HELP_STOP,
} from '@/utils/billingStaffCopy'
import {
  billingLabel,
  classPreview,
  formatInvoiceMoney,
  invoiceClassNames,
  invoiceLineFormula,
  invoiceLinesEditable,
  invoiceOpenedBy,
  invoicePeriodLabel,
  invoicePeriodMonthLabel,
  invoiceReceiptLabel,
  invoiceStatusColor,
  invoiceStatusLabel,
  invoiceStudentLabel,
  isCreditInvoice,
} from '@/utils/invoiceDisplay'
import { useBranding } from '@/composables/useBranding'
import { type CancellableTableSort, sortHeaderTitle, sortIconFor } from '@/utils/tableSort'

export type InvoiceSortKey = 'student' | 'no' | 'staff' | 'classes' | 'total'

const props = defineProps<{
  invoices: TuitionInvoice[]
  filteredInvoices: TuitionInvoice[]
  pagedInvoices: TuitionInvoice[]
  loading: boolean
  allMonths: boolean
  allLocations: boolean
  dateRange?: boolean
  billsCaption: string
  expandedId: string | null
  statusUpdatingId: string | null
  showBillingHelp: boolean
  locationName: (id: string) => string

  // Invoice id → invoice_no of the earliest sibling bill for the same
  // student+month; marks supplementary drafts (補單).
  supplementOf?: Map<string, string | null>
  variant?: 'invoice' | 'credit'
  sort: CancellableTableSort<InvoiceSortKey>
}>()

function supplementTooltip(invoiceId: string): string {
  const no = props.supplementOf?.get(invoiceId)

  return no ? `Adds to bill #${no}` : 'Adds to the earlier bill'
}

function ariaSort(state: CancellableTableSort<InvoiceSortKey>, key: InvoiceSortKey) {
  if (state.key !== key)
    return 'none'

  return state.dir === 1 ? 'ascending' : 'descending'
}

const emit = defineEmits<{
  'update:showBillingHelp': [value: boolean]
  'toggle-expand': [id: string]
  'row-keydown': [event: KeyboardEvent, id: string]
  print: [invoice: TuitionInvoice]
  edit: [invoice: TuitionInvoice]
  credit: [invoice: TuitionInvoice]
  issue: [invoice: TuitionInvoice]
  pay: [invoice: TuitionInvoice]
  void: [invoice: TuitionInvoice]
  remove: [invoice: TuitionInvoice]
  'clear-filters': []
  sort: [key: InvoiceSortKey]
}>()

const { t, brand } = useBranding()
const isCpa = computed(() => brand.value.key === 'cpa')
const showStaff = computed(() => !isCpa.value)
const detailColspan = computed(() => (showStaff.value ? 6 : 5))

function invoiceListWhen(invoice: TuitionInvoice) {
  return invoice.issue_date || invoice.period_start
}
</script>

<template>
  <VCard>
    <VCardItem>
      <VCardTitle class="d-flex align-center flex-wrap gap-2">
        <span>{{ variant === 'credit' ? 'Credit notes' : 'Bills' }}</span>
        <span
          v-if="billsCaption"
          class="text-caption text-medium-emphasis font-weight-regular"
        >
          {{ billsCaption }}
          <template v-if="filteredInvoices.length !== invoices.length">
            matching · {{ invoices.length }} total
          </template>
        </span>
      </VCardTitle>
      <template #append>
        <VBtn
          v-if="variant !== 'credit'"
          variant="text"
          size="small"
          :prepend-icon="showBillingHelp ? 'ri-question-fill' : 'ri-question-line'"
          @click="emit('update:showBillingHelp', !showBillingHelp)"
        >
          How billing works
        </VBtn>
      </template>
      <VCardSubtitle>
        {{ variant === 'credit'
          ? (dateRange
            ? (allMonths ? 'All credit notes. Open a row for line items.' : 'Credit notes in this date range. Open a row for line items.')
            : (allMonths ? 'All credit notes. Open a row for line items.' : 'Credit notes for this calendar month. Open a row for line items.'))
          : (dateRange
            ? (allMonths ? 'All bills. Open a row for line items.' : 'Bills in this date range. Open a row for line items.')
            : (allMonths ? 'All bills. Open a row for line items.' : t('Bills for this calendar month. A student gets one draft; classes added after a bill is issued go on a supplementary draft. Open a row for line items.'))) }}
      </VCardSubtitle>
    </VCardItem>
    <VCardText>
      <VAlert
        v-if="showBillingHelp"
        variant="tonal"
        color="info"
        density="compact"
        class="mb-4"
        closable
        @click:close="emit('update:showBillingHelp', false)"
      >
        <ul class="text-body-2 ps-4 mb-0">
          <li>{{ BILLING_HELP_FIX }}</li>
          <li>{{ BILLING_HELP_STOP }}</li>
          <li>{{ BILLING_HELP_DONT_ONLY_CANCEL }}</li>
          <li>{{ t('One open draft per student per month. If a bill is already issued or paid, Generate puts anything new (a class joined later, a session top-up) on a separate supplementary draft — the issued bill is never changed.') }}</li>
          <li>Monthly classes: billed once for the month, even if they miss days.</li>
          <li>Per-class packages: billed once for the package they bought — not from attendance.</li>
          <li>Private / variable-price classes: leave the class price empty. Record how many sessions were bought, then set the price on a <strong>Manual invoice</strong>.</li>
          <li>Packages with no price yet are skipped by Generate — bill them with a manual invoice.</li>
          <li>{{ t('Inactive classes and monthly classes with no price are skipped. Issued and paid bills are never changed. If a student drops a class after paying, Generate lists it under \'Needs a credit note\' — write a Manual credit note.') }}</li>
          <li>The {{ t('location') }} filter shows bills for that {{ t('location') }}. You only see {{ t('locations') }} assigned to you. All months shows every bill in those {{ t('locations') }}.</li>
        </ul>
      </VAlert>

      <div
        v-if="loading"
        class="text-center py-10"
      >
        <VProgressCircular
          indeterminate
          color="primary"
        />
        <div class="text-caption text-medium-emphasis mt-3">
          Loading bills…
        </div>
      </div>

      <div
        v-else
        class="invoices-table-scroll"
      >
        <VTable
          class="invoices-table"
          :class="{ 'invoices-table--staff': showStaff }"
          density="compact"
          hover
        >
          <thead>
            <tr>
              <th
                class="sortable col-student"
                :aria-sort="ariaSort(sort, 'student')"
                :title="sortHeaderTitle(sort, 'student', t('Student'))"
                @click="emit('sort', 'student')"
              >
                {{ t('Student') }}
                <VIcon
                  :icon="sortIconFor(sort, 'student')"
                  size="14"
                  class="ms-1 sort-icon"
                  :class="{ 'sort-icon--active': sort.key === 'student' }"
                />
              </th>
              <th
                class="sortable col-no"
                :aria-sort="ariaSort(sort, 'no')"
                :title="sortHeaderTitle(sort, 'no', 'No.')"
                @click="emit('sort', 'no')"
              >
                No.
                <VIcon
                  :icon="sortIconFor(sort, 'no')"
                  size="14"
                  class="ms-1 sort-icon"
                  :class="{ 'sort-icon--active': sort.key === 'no' }"
                />
              </th>
              <th
                v-if="showStaff"
                class="sortable col-staff"
                :aria-sort="ariaSort(sort, 'staff')"
                :title="sortHeaderTitle(sort, 'staff', t('Tutor'))"
                @click="emit('sort', 'staff')"
              >
                {{ t('Tutor') }}
                <VIcon
                  :icon="sortIconFor(sort, 'staff')"
                  size="14"
                  class="ms-1 sort-icon"
                  :class="{ 'sort-icon--active': sort.key === 'staff' }"
                />
              </th>
              <th
                class="sortable col-classes"
                :aria-sort="ariaSort(sort, 'classes')"
                :title="sortHeaderTitle(sort, 'classes', t('Classes'))"
                @click="emit('sort', 'classes')"
              >
                {{ t('Classes') }}
                <VIcon
                  :icon="sortIconFor(sort, 'classes')"
                  size="14"
                  class="ms-1 sort-icon"
                  :class="{ 'sort-icon--active': sort.key === 'classes' }"
                />
              </th>
              <th
                class="sortable col-status-total text-end"
                :aria-sort="ariaSort(sort, 'total')"
                :title="sortHeaderTitle(sort, 'total', 'Total')"
                @click="emit('sort', 'total')"
              >
                <span class="sort-label">
                  {{ isCpa ? 'Total / Status' : 'Status / Total' }}
                  <VIcon
                    :icon="sortIconFor(sort, 'total')"
                    size="14"
                    class="ms-1 sort-icon"
                    :class="{ 'sort-icon--active': sort.key === 'total' }"
                  />
                </span>
              </th>
              <th class="col-actions">
                Actions
              </th>
            </tr>
          </thead>
          <tbody>
            <template
              v-for="invoice in pagedInvoices"
              :key="invoice.id"
            >
              <tr
                class="invoice-row"
                :class="[
                  `invoice-row--${invoice.status}`,
                  { 'invoice-row--expanded': expandedId === invoice.id },
                ]"
                tabindex="0"
                :aria-expanded="expandedId === invoice.id"
                :aria-label="`${invoiceStudentLabel(invoice)}, ${invoiceStatusLabel[invoice.status] ?? invoice.status}`"
                @click="emit('toggle-expand', invoice.id)"
                @keydown="emit('row-keydown', $event, invoice.id)"
              >
                <td class="col-student">
                  <div
                    class="student-name"
                    :title="invoiceStudentLabel(invoice)"
                  >
                    <span class="student-name__text">{{ invoiceStudentLabel(invoice) }}</span>
                  </div>
                  <div class="student-meta text-caption text-medium-emphasis">
                    <span v-if="invoice.unit_code">{{ invoice.unit_code }}</span>
                    <VChip
                      v-if="isCreditInvoice(invoice)"
                      size="x-small"
                      color="secondary"
                      label
                    >
                      Credit
                    </VChip>
                    <span
                      v-if="allLocations && locationName(invoice.location_id)"
                      class="student-meta__location"
                      :title="locationName(invoice.location_id)"
                    >{{ locationName(invoice.location_id) }}</span>
                  </div>
                </td>
                <td class="col-no invoice-no">
                  <div>{{ invoice.invoice_no ?? '—' }}</div>
                  <VChip
                    v-if="invoice.kind === 'manual'"
                    size="x-small"
                    color="info"
                    label
                    class="invoice-no__chip"
                  >
                    Manual
                  </VChip>
                  <div
                    v-if="invoice.receipt_no && !isCpa"
                    class="text-caption text-medium-emphasis"
                  >
                    {{ invoice.receipt_no }}
                  </div>
                  <div
                    v-if="invoice.source_invoice_no"
                    class="text-caption text-medium-emphasis"
                  >
                    Original {{ invoice.source_invoice_no }}
                  </div>
                </td>
                <td
                  v-if="showStaff"
                  class="col-staff"
                >
                  <div
                    v-if="invoiceOpenedBy(invoice)"
                    class="staff-name"
                    :title="invoiceOpenedBy(invoice)"
                  >
                    {{ invoiceOpenedBy(invoice) }}
                  </div>
                  <span
                    v-else
                    class="text-disabled"
                  >—</span>
                </td>
                <td class="col-classes">
                  <div
                    class="class-preview"
                    :title="invoiceClassNames(invoice).join(' · ') || undefined"
                  >
                    {{ classPreview(invoice) }}
                  </div>
                  <div class="text-caption text-medium-emphasis text-truncate">
                    {{ isCpa ? invoiceListWhen(invoice) : invoicePeriodLabel(invoice) }}
                    · {{ invoice.lines.length }} line{{ invoice.lines.length === 1 ? '' : 's' }}
                    <VIcon
                      size="14"
                      class="ms-1"
                      aria-hidden="true"
                    >
                      {{ expandedId === invoice.id ? 'ri-arrow-up-s-line' : 'ri-arrow-down-s-line' }}
                    </VIcon>
                  </div>
                </td>
                <td class="col-status-total text-end">
                  <div
                    class="status-total"
                    :class="{ 'status-total--amount-first': isCpa }"
                  >
                    <VChip
                      size="x-small"
                      label
                      :color="invoiceStatusColor[invoice.status] ?? 'grey'"
                    >
                      {{ invoiceStatusLabel[invoice.status] ?? invoice.status }}
                    </VChip>
                    <VChip
                      v-if="supplementOf?.has(invoice.id)"
                      size="x-small"
                      label
                      color="info"
                      variant="tonal"
                    >
                      <VTooltip
                        activator="parent"
                        location="top"
                        :text="supplementTooltip(invoice.id)"
                      />
                      補單 · Supplement
                    </VChip>
                    <div class="status-total__amount font-weight-medium tabular-nums">
                      {{ formatInvoiceMoney(Number(invoice.total), invoice.currency) }}
                    </div>
                  </div>
                </td>
                <td
                  class="col-actions text-end"
                  @click.stop
                >
                  <div class="invoice-actions">
                    <VBtn
                      v-if="invoice.status !== 'void'"
                      icon="ri-printer-line"
                      size="x-small"
                      variant="text"
                      aria-label="Print invoice"
                      title="Print / reprint"
                      @click="emit('print', invoice)"
                    />
                    <VBtn
                      v-if="invoiceLinesEditable(invoice.status)"
                      icon="ri-pencil-line"
                      size="x-small"
                      variant="text"
                      aria-label="Edit bill"
                      title="Edit this bill"
                      @click="emit('edit', invoice)"
                    />
                    <VBtn
                      v-if="variant !== 'credit' && invoice.status === 'paid'"
                      icon="ri-refund-2-line"
                      size="x-small"
                      variant="text"
                      aria-label="Credit note"
                      title="Credit note"
                      @click="emit('credit', invoice)"
                    />
                    <VBtn
                      v-if="invoice.status === 'draft'"
                      icon="ri-file-check-line"
                      size="x-small"
                      variant="text"
                      color="primary"
                      aria-label="Issue bill"
                      title="Issue bill"
                      :loading="statusUpdatingId === invoice.id"
                      @click="emit('issue', invoice)"
                    />
                    <VBtn
                      v-if="invoice.status === 'issued'"
                      icon="ri-money-dollar-circle-line"
                      size="x-small"
                      variant="text"
                      color="success"
                      aria-label="Mark paid"
                      title="Mark paid — open a receipt"
                      @click="emit('pay', invoice)"
                    />
                    <VBtn
                      v-if="invoice.status === 'draft' || invoice.status === 'issued'"
                      icon="ri-close-circle-line"
                      size="x-small"
                      variant="text"
                      color="error"
                      aria-label="Cancel this bill"
                      title="Cancel this bill"
                      :loading="statusUpdatingId === invoice.id"
                      @click="emit('void', invoice)"
                    />
                    <VBtn
                      v-if="invoice.status === 'void'"
                      icon="ri-delete-bin-line"
                      size="x-small"
                      variant="text"
                      color="error"
                      aria-label="Remove cancelled bill"
                      title="Remove cancelled bill"
                      :loading="statusUpdatingId === invoice.id"
                      @click="emit('remove', invoice)"
                    />
                  </div>
                </td>
              </tr>
              <tr
                v-if="expandedId === invoice.id"
                class="invoice-detail-row"
              >
                <td :colspan="detailColspan">
                  <div class="invoice-slip">
                    <div
                      class="invoice-slip__meta"
                      :class="{ 'invoice-slip__meta--receipt': isCpa && invoice.receipt_no }"
                    >
                      <span
                        v-if="isCpa && invoice.receipt_no"
                        class="invoice-slip__receipt"
                      >
                        {{ invoiceReceiptLabel(invoice) }}
                      </span>
                      <span>
                        {{ invoice.kind === 'manual'
                          ? 'Manual invoice — lines were typed when it was issued.'
                          : 'Prices were copied when this bill was made. Changing the class later does not change issued or paid bills.' }}
                      </span>
                      <span>Period: {{ isCpa ? invoicePeriodMonthLabel(invoice) : invoicePeriodLabel(invoice) }}</span>
                      <span v-if="invoice.source_invoice_no">
                        Original invoice: {{ invoice.source_invoice_no }}
                      </span>
                      <span v-if="invoice.linked_credit_notes?.length">
                        Credit notes:
                        {{ invoice.linked_credit_notes.map(note => note.invoice_no || '—').join(', ') }}
                      </span>
                      <span v-if="invoiceOpenedBy(invoice)">
                        {{ t('Tutor') }} <strong>{{ invoiceOpenedBy(invoice) }}</strong>
                      </span>
                      <span v-if="invoice.notes">
                        Remark: {{ invoice.notes }}
                      </span>
                    </div>
                    <VTable
                      density="compact"
                      class="invoice-lines"
                    >
                      <thead>
                        <tr>
                          <th>{{ t('Class') }}</th>
                          <th>{{ isCpa ? 'Staff' : 'Teacher' }}</th>
                          <th>{{ isCpa ? 'Billing' : 'How billed' }}</th>
                          <th>Calculation</th>
                          <th class="text-end">
                            Amount
                          </th>
                        </tr>
                      </thead>
                      <tbody>
                        <tr
                          v-for="line in invoice.lines"
                          :key="line.id"
                        >
                          <td>
                            {{ line.name_zh }}
                            <div class="text-caption text-medium-emphasis">
                              {{ line.sku_code }}
                            </div>
                          </td>
                          <td class="text-body-2">
                            {{ line.staff_name || '—' }}
                          </td>
                          <td>
                            <VChip
                              size="x-small"
                              variant="tonal"
                              label
                            >
                              {{ billingLabel(line.billing_unit, isCpa) }}
                            </VChip>
                          </td>
                          <td class="text-medium-emphasis tabular-nums">
                            {{ invoiceLineFormula(line, invoice.currency) }}
                          </td>
                          <td class="text-end font-weight-medium text-no-wrap tabular-nums">
                            {{ formatInvoiceMoney(Number(line.amount), invoice.currency) }}
                          </td>
                        </tr>
                        <tr v-if="invoice.lines.length === 0">
                          <td
                            colspan="5"
                            class="text-medium-emphasis"
                          >
                            No chargeable classes this month.
                          </td>
                        </tr>
                      </tbody>
                    </VTable>
                  </div>
                </td>
              </tr>
            </template>
            <tr v-if="!loading && filteredInvoices.length === 0">
              <td
                :colspan="detailColspan"
                class="text-center py-10"
              >
                <div class="invoice-empty">
                  <VIcon
                    size="36"
                    class="mb-2 text-medium-emphasis"
                    aria-hidden="true"
                  >
                    ri-file-list-3-line
                  </VIcon>
                  <template v-if="invoices.length === 0">
                    <div class="text-body-1 font-weight-medium">
                      {{ variant === 'credit'
                        ? (dateRange
                          ? (allMonths ? 'No credit notes yet' : 'No credit notes in this date range')
                          : (allMonths ? 'No credit notes yet' : 'No credit notes this month'))
                        : (dateRange
                          ? (allMonths ? 'No bills yet' : 'No bills in this date range')
                          : (allMonths ? 'No bills yet' : 'No bills this month')) }}
                    </div>
                    <div class="text-medium-emphasis mt-1">
                      <template v-if="variant === 'credit'">
                        Create a credit note, or open a paid invoice and issue a refund.
                      </template>
                      <template v-else-if="allMonths">
                        Pick a month and generate, or create a manual invoice.
                      </template>
                      <template v-else>
                        {{ t('Join students with billed dates (and packages bought for per-class courses), then Generate.') }}
                      </template>
                    </div>
                  </template>
                  <template v-else>
                    <div class="text-body-1 font-weight-medium">
                      {{ variant === 'credit' ? 'No credit notes match this search or status' : 'No bills match this search or status' }}
                    </div>
                    <VBtn
                      class="mt-3"
                      size="small"
                      variant="tonal"
                      prepend-icon="ri-filter-off-line"
                      @click="emit('clear-filters')"
                    >
                      Clear filters
                    </VBtn>
                  </template>
                </div>
              </td>
            </tr>
          </tbody>
        </VTable>
      </div>
      <slot name="pagination" />
    </VCardText>
  </VCard>
</template>

<style scoped lang="scss">
.invoices-table-scroll {
  overflow-x: hidden;
}

.invoices-table :deep(table) {
  width: 100%;
  table-layout: fixed;
}

.invoices-table :deep(thead th),
.invoices-table :deep(tbody td) {
  vertical-align: middle;
}

.invoices-table :deep(thead th) {
  white-space: nowrap;
}

.invoices-table :deep(.col-student) {
  width: 24%;
  padding-left: 12px;
  overflow: hidden;
}

.invoices-table :deep(.col-no) {
  width: 16%;
}

.invoices-table :deep(.col-staff) {
  width: 10%;
}

.invoices-table :deep(.col-classes) {
  width: 32%;
}

.invoices-table :deep(.col-status-total) {
  width: 16%;
}

.invoices-table :deep(.col-actions) {
  width: 12%;
}

.invoices-table--staff :deep(.col-student) {
  width: 20%;
}

.invoices-table--staff :deep(.col-no) {
  width: 15%;
}

.invoices-table--staff :deep(.col-classes) {
  width: 29%;
}

.invoices-table--staff :deep(.col-status-total) {
  width: 14%;
}

.invoices-table :deep(.student-name),
.invoices-table :deep(.class-preview),
.invoices-table :deep(.staff-name) {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.invoices-table :deep(.student-name) {
  display: flex;
  align-items: center;
  gap: 6px;
  font-weight: 500;
}

.invoices-table :deep(.student-name__text),
.invoices-table :deep(.class-preview) {
  display: -webkit-box;
  overflow: hidden;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  white-space: normal;
  min-width: 0;
}

.invoices-table :deep(.student-meta) {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px;
  min-width: 0;
}

.invoices-table :deep(.student-meta__location) {
  min-width: 0;
  overflow-wrap: anywhere;
}

.invoices-table :deep(.invoice-no__chip) {
  margin-top: 4px;
}

.invoices-table :deep(.col-no),
.invoices-table :deep(.status-total__amount) {
  white-space: nowrap;
}

.status-total {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 4px;
}

.status-total--amount-first .status-total__amount {
  order: -1;
}

.invoice-actions {
  display: grid;
  grid-template-columns: repeat(2, auto);
  justify-content: end;
  justify-items: center;
}

.invoice-no,
.tabular-nums {
  font-variant-numeric: tabular-nums;
}

.invoice-no {
  letter-spacing: 0.02em;
  font-weight: 600;
}

th.sortable {
  cursor: pointer;
  user-select: none;
  white-space: nowrap;
}

th.sortable:hover {
  color: rgb(var(--v-theme-primary));
}

.sort-label {
  display: inline-flex;
  align-items: center;
}

.sort-icon {
  opacity: 0.3;
}

.sort-icon--active {
  opacity: 1;
  color: rgb(var(--v-theme-primary));
}

.invoice-row {
  cursor: pointer;
}

.invoice-row td:first-child {
  box-shadow: inset 3px 0 0 rgba(var(--v-theme-on-surface), 0.16);
}

.invoice-row--draft td:first-child {
  box-shadow: inset 3px 0 0 rgb(var(--v-theme-warning));
}

.invoice-row--issued td:first-child {
  box-shadow: inset 3px 0 0 rgb(var(--v-theme-info));
}

.invoice-row--paid td:first-child {
  box-shadow: inset 3px 0 0 rgb(var(--v-theme-success));
}

.invoice-row--void {
  opacity: 0.72;
}

.invoice-row--void td:first-child {
  box-shadow: inset 3px 0 0 rgba(var(--v-theme-on-surface), 0.28);
}

.invoice-row--expanded {
  background: rgba(var(--v-theme-on-surface), 0.04);
}

.invoice-row:focus-visible {
  outline: 2px solid rgb(var(--v-theme-primary));
  outline-offset: -2px;
}

.invoice-detail-row td {
  background: rgba(var(--v-theme-on-surface), 0.03);
  padding-block: 12px !important;
}

.invoice-slip {
  border: 1px dashed rgba(var(--v-theme-on-surface), 0.16);
  border-radius: 10px;
  padding: 12px 14px;
  background:
    linear-gradient(180deg, rgba(var(--v-theme-on-surface), 0.02), transparent 48px),
    rgb(var(--v-theme-surface));
}

.invoice-slip__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 16px;
  margin-bottom: 10px;
  color: rgba(var(--v-theme-on-surface), 0.64);
  font-size: 0.75rem;
  line-height: 1.4;
}

// Inline flow keeps the receipt in the top-right corner while later lines use the full width.
.invoice-slip__meta--receipt {
  display: flow-root;
  margin-block-end: 2px;

  > span:not(.invoice-slip__receipt) {
    display: inline-block;
    margin-block-end: 8px;
    margin-inline-end: 16px;
    vertical-align: top;
  }
}

.invoice-slip__receipt {
  float: inline-end;
  max-inline-size: 50%;
  margin-block-end: 8px;
  margin-inline-start: 16px;
  color: rgba(var(--v-theme-on-surface), 0.87);
  font-size: 0.75rem;
  font-weight: 500;
  line-height: 1.4;
  overflow-wrap: anywhere;
  text-align: end;
}

.invoice-lines {
  background: transparent;
}

.invoice-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  max-width: 28rem;
  margin-inline: auto;
}

@media (prefers-reduced-motion: reduce) {
  .invoice-row {
    transition: none;
  }
}
</style>
