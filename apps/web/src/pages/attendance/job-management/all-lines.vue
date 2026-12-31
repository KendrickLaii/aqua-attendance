<script setup lang="ts">
import {
  type ReviewQueueParams,
  type TimesheetAccess,
  type TimesheetEntry,
  type TimesheetHistoryTarget,
  type TimesheetReportSummary,
  type TimesheetStatus,
  deleteTimesheetLine,
  exportTimesheetReport,
  getTimesheetAccess,
  getTimesheetReport,
} from '@/api/attendance/timesheets'
import DateRangePresets from '@/components/attendance/jobManagement/DateRangePresets.vue'
import TimesheetHistoryDialog from '@/components/attendance/jobManagement/TimesheetHistoryDialog.vue'
import { useAutoClearAlerts } from '@/composables/useAutoClearAlert'
import { useJobFilterOptions } from '@/composables/useJobFilterOptions'
import { formatApiError } from '@/utils/formatApiDetail'
import { toIsoDate } from '@/utils/shiftDisplay'
import {
  approvedByLabel,
  dateOnly,
  hrReviewLabel,
  hrStatusColor,
  hrStatusLabel,
  onBehalfLabels,
  personName,
  personOption,
  timesheetCompliance,
  timesheetStatusColor,
  timesheetStatusLabel,
  weekdayLabel,
} from '@/utils/timesheetDisplay'

definePage({ meta: {} })

const PAGE_SIZE = 100

const { authStore, ensureAccess } = useAttendanceAdminGate()

const today = new Date()
const dateFrom = ref(toIsoDate(new Date(today.getFullYear(), today.getMonth(), 1)))
const dateTo = ref(toIsoDate(new Date(today.getFullYear(), today.getMonth() + 1, 0)))
const statusFilter = ref<TimesheetStatus | 'any'>('any')
const filterStaff = ref('')
const filterRole = ref('')
const filterGrade = ref('')
const filterTeam = ref('')
const filterCompliance = ref('')

const access = ref<TimesheetAccess | null>(null)
const entries = ref<TimesheetEntry[]>([])
const summary = ref<TimesheetReportSummary | null>(null)
const page = ref(1)
const exporting = ref(false)
const historyTarget = ref<TimesheetHistoryTarget | null>(null)
const loading = ref(true)
const loadError = ref('')
const deleteTarget = ref<TimesheetEntry | null>(null)
const deleting = ref(false)
const deleteError = ref('')

useAutoClearAlerts(loadError)

const { roleOptions, gradeOptions, loadFilterOptions } = useJobFilterOptions(message => {
  loadError.value = message
})

const statusOptions: { title: string; value: TimesheetStatus | 'any' }[] = [
  { title: 'All statuses', value: 'any' },
  { title: 'Submitted', value: 'submitted' },
  { title: 'Queried', value: 'queried' },
  { title: 'Approved', value: 'approved' },
]

const staffOptions = computed(() => [
  { title: 'All staff', value: '' },
  ...(access.value?.report_staff ?? []).map(personOption),
])

const teamOptions = computed(() => [
  { title: 'All Teams', value: '' },
  ...(access.value?.teams ?? []).map(team => ({ title: team.name, value: team.id })),
])

const complianceOptions = [
  { title: 'All checks', value: '' },
  { title: 'Pass', value: 'pass' },
  { title: 'Pending', value: 'pending' },
  { title: 'Alerts', value: 'alerts' },
]

const totalPages = computed(() => Math.max(1, Math.ceil((summary.value?.line_count ?? 0) / PAGE_SIZE)))

const scopeText = computed(() => {
  if (access.value?.sees_assigned_only)
    return 'Your own submitted lines and the lines assigned to you for approval.'
  if (access.value?.can_hr_review)
    return 'Every submitted timesheet in the firm.'

  return 'Every submitted timesheet for staff in your team, plus any lines assigned to you.'
})

const cards = computed(() => {
  const ep = summary.value?.ep_hours ?? 0
  const eqr = summary.value?.eqr_hours ?? 0
  const manager = summary.value?.manager_hours ?? 0
  const staff = summary.value?.staff_hours ?? 0
  const leaders = ep + eqr + manager
  const engaged = leaders + staff
  const ot = summary.value?.ot_hours ?? 0
  const pie = summary.value?.pie_hours ?? 0
  const alerts = summary.value?.alert_line_count ?? 0

  return [
    { label: 'Engagement Partner (EP) Hrs', value: ep.toFixed(1) },
    { label: 'EQCR Partner (EQR) Hrs', value: eqr.toFixed(1) },
    { label: 'Audit Manager Hrs', value: manager.toFixed(1) },
    { label: 'Audit Senior & Staff Hrs', value: staff.toFixed(1) },
    { label: 'Leadership Supervision %', value: engaged ? `${Math.round((leaders / engaged) * 100)}%` : '—' },
    { label: 'Total Overtime Hrs', value: ot.toFixed(1) },
    { label: 'PIE Audit Hrs', value: pie.toFixed(1) },
    { label: 'AFRC Alerts', value: String(alerts), color: alerts ? 'error' : undefined },
  ]
})

onMounted(async () => {
  if (!(await ensureAccess({ requireAdmin: false })))
    return
  loadFilterOptions()
  try {
    access.value = await getTimesheetAccess()
  }
  catch (e) {
    loadError.value = formatApiError(e, 'Could not check your access.')
  }
  await loadReport()
})

function filters(): ReviewQueueParams {
  return {
    scope: 'all',
    status: statusFilter.value,
    date_from: dateFrom.value || undefined,
    date_to: dateTo.value || undefined,
    staff_unit_id: filterStaff.value || undefined,
    role_id: filterRole.value || undefined,
    audit_grade_id: filterGrade.value || undefined,
    location_id: filterTeam.value || undefined,
    compliance: filterCompliance.value === 'pass' || filterCompliance.value === 'pending' || filterCompliance.value === 'alerts'
      ? filterCompliance.value
      : undefined,
  }
}

let requestId = 0

async function loadReport() {
  if (!access.value?.can_view_team) {
    loading.value = false

    return
  }
  const current = ++requestId

  loading.value = true
  loadError.value = ''
  try {
    const result = await getTimesheetReport({ ...filters(), page: page.value, page_size: PAGE_SIZE })
    if (current !== requestId)
      return
    entries.value = result.entries
    summary.value = result.summary
    page.value = result.page
  }
  catch (e) {
    if (current !== requestId)
      return
    entries.value = []
    summary.value = null
    loadError.value = formatApiError(e, 'Failed to load timesheets.')
  }
  finally {
    if (current === requestId)
      loading.value = false
  }
}

async function confirmDelete() {
  if (!deleteTarget.value)
    return
  deleting.value = true
  deleteError.value = ''
  try {
    await deleteTimesheetLine(deleteTarget.value.id)
    deleteTarget.value = null
    await loadReport()
  }
  catch (e) {
    deleteError.value = formatApiError(e, 'Could not delete this line.')
  }
  finally {
    deleting.value = false
  }
}

async function exportExcel() {
  exporting.value = true
  try {
    await exportTimesheetReport(filters())
  }
  catch (e) {
    loadError.value = formatApiError(e, 'Could not export. Try a shorter period.')
  }
  finally {
    exporting.value = false
  }
}

watch([statusFilter, dateFrom, dateTo, filterStaff, filterRole, filterGrade, filterTeam, filterCompliance], () => {
  page.value = 1
  loadReport()
})
</script>

<template>
  <VContainer>
    <div class="text-h5 font-weight-medium">
      All Timesheets
    </div>
    <div class="text-body-2 text-medium-emphasis mb-3">
      Report only. {{ scopeText }} Approve or query in Approvals.
    </div>

    <VAlert
      v-if="access && !access.can_view_team"
      type="info"
      variant="tonal"
      class="mb-4"
    >
      Only admins, HR reviewers, approvers and staff whose Firm Grade manages a team can see this report. Your own lines are in Daily Timesheet.
    </VAlert>
    <VAlert
      v-if="loadError"
      type="error"
      variant="tonal"
      class="mb-4"
      closable
      @click:close="loadError = ''"
    >
      {{ loadError }}
    </VAlert>

    <template v-if="access?.can_view_team">
      <div class="jm-toolbar mb-2">
        <VSelect
          v-model="statusFilter"
          class="jm-field"
          :items="statusOptions"
          label="Status"
          density="compact"
          hide-details
        />
        <VSelect
          v-if="teamOptions.length > 1"
          v-model="filterTeam"
          class="jm-field"
          :items="teamOptions"
          label="Team"
          density="compact"
          hide-details
        />
        <VAutocomplete
          v-model="filterStaff"
          class="jm-field jm-field-wide"
          :items="staffOptions"
          label="Staff / Partner Name"
          density="compact"
          hide-details
        />
        <VSelect
          v-model="filterCompliance"
          class="jm-field"
          :items="complianceOptions"
          label="AFRC Compliance Check"
          density="compact"
          hide-details
        />
        <VSelect
          v-model="filterRole"
          class="jm-field"
          :items="roleOptions"
          label="Role on Engagement"
          density="compact"
          hide-details
        />
        <VSelect
          v-model="filterGrade"
          class="jm-field"
          :items="gradeOptions"
          label="Firm Grade"
          density="compact"
          hide-details
        />
        <VTextField
          v-model="dateFrom"
          class="jm-field"
          type="date"
          label="From"
          density="compact"
          hide-details
        />
        <VTextField
          v-model="dateTo"
          class="jm-field"
          type="date"
          label="To"
          density="compact"
          hide-details
        />
        <VBtn
          variant="tonal"
          prepend-icon="ri-file-excel-2-line"
          :loading="exporting"
          :disabled="!summary?.line_count"
          @click="exportExcel"
        >
          Export Excel
        </VBtn>
      </div>
      <DateRangePresets
        v-model:from="dateFrom"
        v-model:to="dateTo"
        class="mb-4"
      />

      <VRow class="mb-2">
        <VCol
          v-for="card in cards"
          :key="card.label"
          cols="6"
          sm="3"
          lg="3"
        >
          <VCard variant="outlined">
            <VCardText class="py-3">
              <div class="text-caption text-medium-emphasis">
                {{ card.label }}
              </div>
              <div
                class="text-h6"
                :class="card.color ? `text-${card.color}` : ''"
              >
                {{ card.value }}
              </div>
            </VCardText>
          </VCard>
        </VCol>
      </VRow>

      <VCard :loading="loading">
        <div class="ts-table-scroll">
          <VTable class="ts-table jm-data">
            <thead>
              <tr>
                <th class="col-status">
                  Status
                </th>
                <th>Staff / Partner Name</th>
                <th>Firm Grade</th>
                <th>Work Date</th>
                <th>Day</th>
                <th>Time Category</th>
                <th>Engagement / Activity ID</th>
                <th>Client Code</th>
                <th>Company / Non-Chargeable Name</th>
                <th>PIE / Non-PIE (AFRC)</th>
                <th>Engagement Type & Period</th>
                <th>Role on Engagement</th>
                <th>Audit Phase (AFRC Annex D)</th>
                <th>Work Performed / Audit Area & WP Ref</th>
                <th>Work Location</th>
                <th class="text-end">
                  Normal Hours
                </th>
                <th class="text-end">
                  Overtime (OT) Hours
                </th>
                <th class="text-end">
                  Total Actual Hours
                </th>
                <th>Monday Submission Date</th>
                <th>Approved By (Mgr / EP / QMP)</th>
                <th>Approval Date</th>
                <th>HR / Admin Verified</th>
                <th>AFRC Compliance Check</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="entry in entries"
                :key="entry.id"
              >
                <td class="col-status">
                  <VChip
                    size="small"
                    label
                    :color="timesheetStatusColor(entry.status)"
                  >
                    {{ timesheetStatusLabel(entry.status) }}
                  </VChip>
                  <div
                    v-if="entry.review_note"
                    class="text-caption text-medium-emphasis ts-note"
                  >
                    {{ entry.review_note }}
                  </div>
                  <VBtn
                    icon="ri-history-line"
                    size="x-small"
                    variant="text"
                    title="History"
                    :aria-label="`History of ${entry.work_date}`"
                    @click="historyTarget = { title: `${personName(entry.staff)} · ${entry.work_date}`, entryId: entry.id }"
                  />
                </td>
                <td>
                  {{ personName(entry.staff) }}
                  <div class="text-caption text-medium-emphasis">
                    {{ entry.staff?.code }}
                  </div>
                  <div
                    v-for="label in onBehalfLabels(entry)"
                    :key="label"
                    class="text-caption text-medium-emphasis"
                  >
                    {{ label }}
                  </div>
                </td>
                <td>{{ entry.audit_grade?.label ?? '—' }}</td>
                <td>{{ entry.work_date }}</td>
                <td>{{ weekdayLabel(entry.work_date) }}</td>
                <td>{{ entry.category?.label ?? '—' }}</td>
                <td class="font-weight-medium">
                  {{ entry.job?.code ?? entry.activity?.code ?? '—' }}
                </td>
                <td>{{ entry.job?.client?.code ?? '—' }}</td>
                <td>{{ entry.job?.client?.full_name ?? entry.activity?.label ?? '—' }}</td>
                <td>
                  <template v-if="entry.job">
                    {{ entry.job.entity_category === 'pie' ? 'PIE (Listed)' : 'Non-PIE' }}
                  </template>
                  <template v-else>
                    N/A
                  </template>
                </td>
                <td>{{ entry.job?.engagement ?? 'N/A' }}</td>
                <td>{{ entry.role?.label ?? 'N/A - Non-Chargeable' }}</td>
                <td>{{ entry.phase?.label ?? 'N/A - Non-Chargeable' }}</td>
                <td class="ts-desc">
                  {{ entry.description ?? '' }}
                </td>
                <td>{{ entry.work_location?.label ?? '—' }}</td>
                <td class="text-end">
                  {{ entry.normal_hours.toFixed(1) }}
                </td>
                <td class="text-end">
                  {{ entry.ot_hours.toFixed(1) }}
                </td>
                <td class="text-end font-weight-medium">
                  {{ entry.total_hours.toFixed(1) }}
                </td>
                <td>{{ dateOnly(entry.first_submitted_at ?? entry.submitted_at) }}</td>
                <td>{{ approvedByLabel(entry) }}</td>
                <td>{{ entry.status === 'approved' ? dateOnly(entry.reviewed_at) : '—' }}</td>
                <td>
                  <VChip
                    v-if="entry.hr_status || entry.status === 'approved'"
                    size="small"
                    label
                    :color="hrStatusColor(entry)"
                  >
                    {{ hrStatusLabel(entry) }}
                  </VChip>
                  <template v-else>
                    —
                  </template>
                  <div
                    v-if="entry.hr_reviewed_at"
                    class="text-caption text-medium-emphasis"
                  >
                    {{ hrReviewLabel(entry) }}
                  </div>
                  <div
                    v-if="entry.hr_note"
                    class="text-caption ts-desc"
                  >
                    {{ entry.hr_note }}
                  </div>
                </td>
                <td>
                  <VChip
                    v-if="timesheetCompliance(entry) === 'pass'"
                    size="small"
                    color="success"
                    variant="tonal"
                  >
                    Pass
                  </VChip>
                  <VChip
                    v-else-if="timesheetCompliance(entry) === 'pending'"
                    size="small"
                    variant="tonal"
                  >
                    Pending
                  </VChip>
                  <div
                    v-for="alert in entry.alerts"
                    v-else
                    :key="alert.code"
                    class="text-caption text-error"
                  >
                    {{ alert.message }}
                  </div>
                  <VBtn
                    v-if="authStore.isSuperAdmin"
                    class="mt-1"
                    size="x-small"
                    color="error"
                    variant="text"
                    @click="deleteTarget = entry"
                  >
                    Delete
                  </VBtn>
                </td>
              </tr>
              <tr v-if="!entries.length && !loading">
                <td
                  colspan="23"
                  class="text-center text-medium-emphasis py-8"
                >
                  Nothing to show.
                </td>
              </tr>
            </tbody>
          </VTable>
        </div>
        <div
          v-if="summary?.line_count"
          class="d-flex flex-wrap align-center justify-space-between gap-2 pa-3"
        >
          <span class="text-caption text-medium-emphasis">
            {{ summary.line_count }} lines · {{ summary.total_hours.toFixed(1) }} h<template v-if="totalPages > 1">
              · page {{ page }} of {{ totalPages }}. Totals and Excel export cover every page.
            </template>
          </span>
          <VPagination
            v-if="totalPages > 1"
            v-model="page"
            :length="totalPages"
            :total-visible="5"
            density="compact"
            @update:model-value="loadReport"
          />
        </div>
      </VCard>
    </template>
    <TimesheetHistoryDialog
      :target="historyTarget"
      @close="historyTarget = null"
    />
    <AttendanceConfirmDialog
      :model-value="!!deleteTarget"
      title="Delete this timesheet line?"
      confirm-label="Delete"
      :loading="deleting"
      :error="deleteError"
      @update:model-value="!$event && (deleteTarget = null)"
      @confirm="confirmDelete"
      @clear-error="deleteError = ''"
    >
      The line is removed. Its history stays.
    </AttendanceConfirmDialog>
  </VContainer>
</template>

<style scoped lang="scss">
@use "@/components/attendance/jobManagement/job-tables.scss";
.jm-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
}

.jm-field {
  flex: 1 1 160px;
  max-width: 220px;
  min-width: 150px;
}

.jm-field-wide {
  flex-basis: 220px;
  max-width: 280px;
}

.ts-table-scroll {
  overflow-x: auto;
}

.ts-table :deep(thead th) {
  white-space: nowrap;
}

.ts-table :deep(.ts-desc) {
  white-space: normal;
  min-width: 220px;
}

.ts-table :deep(td.col-status .ts-note) {
  display: block;
  max-width: 7.5rem;
  white-space: normal;
}
</style>
