<script setup lang="ts">
import {
  type TimesheetAccess,
  type TimesheetEntry,
  type TimesheetStatus,
  getReviewQueue,
  getTimesheetAccess,
} from '@/api/attendance/timesheets'
import DateRangePresets from '@/components/attendance/jobManagement/DateRangePresets.vue'
import { useAutoClearAlerts } from '@/composables/useAutoClearAlert'
import { formatApiError } from '@/utils/formatApiDetail'
import { toIsoDate } from '@/utils/shiftDisplay'
import { enteredOnBehalfBy, timesheetStatusColor, timesheetStatusLabel, weekdayLabel } from '@/utils/timesheetDisplay'

definePage({ meta: {} })

const { ensureAccess } = useAttendanceAdminGate()

const today = new Date()
const dateFrom = ref(toIsoDate(new Date(today.getFullYear(), today.getMonth(), 1)))
const dateTo = ref(toIsoDate(new Date(today.getFullYear(), today.getMonth() + 1, 0)))
const statusFilter = ref<TimesheetStatus | 'any'>('any')
const filterStaff = ref('')

const access = ref<TimesheetAccess | null>(null)
const entries = ref<TimesheetEntry[]>([])
const loading = ref(true)
const loadError = ref('')

useAutoClearAlerts(loadError)

const statusOptions: { title: string; value: TimesheetStatus | 'any' }[] = [
  { title: 'All statuses', value: 'any' },
  { title: 'Submitted', value: 'submitted' },
  { title: 'Queried', value: 'queried' },
  { title: 'Approved', value: 'approved' },
]

const staffOptions = computed(() => [
  { title: 'All staff', value: '' },
  ...(access.value?.staff ?? []).map(s => ({ title: `${s.full_name} (${s.code})`, value: s.id })),
])

const SENIOR_AND_STAFF = ['senior', 'assistant', 'specialist']

const cards = computed(() => {
  const byRole = (keys: string[]) => entries.value
    .filter(e => e.role?.system_key && keys.includes(e.role.system_key))
    .reduce((sum, e) => sum + e.total_hours, 0)

  const ep = byRole(['ep'])
  const eqr = byRole(['eqr'])
  const manager = byRole(['manager'])
  const staff = byRole(SENIOR_AND_STAFF)
  const leaders = ep + eqr + manager
  const engaged = leaders + staff
  const ot = entries.value.reduce((sum, e) => sum + e.ot_hours, 0)
  const pie = entries.value.filter(e => e.job?.entity_category === 'pie').reduce((sum, e) => sum + e.total_hours, 0)
  const alerts = entries.value.filter(e => e.alerts.length).length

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
  try {
    access.value = await getTimesheetAccess()
  }
  catch (e) {
    loadError.value = formatApiError(e, 'Could not check your access.')
  }
  await loadReport()
})

async function loadReport() {
  if (!access.value?.can_view_team) {
    loading.value = false

    return
  }
  loading.value = true
  loadError.value = ''
  try {
    entries.value = await getReviewQueue({
      scope: 'all',
      status: statusFilter.value,
      date_from: dateFrom.value || undefined,
      date_to: dateTo.value || undefined,
      staff_unit_id: filterStaff.value || undefined,
    })
  }
  catch (e) {
    entries.value = []
    loadError.value = formatApiError(e, 'Failed to load timesheets.')
  }
  finally {
    loading.value = false
  }
}

watch([statusFilter, dateFrom, dateTo, filterStaff], () => loadReport())

function dateOnly(value: string | null) {
  return value ? value.slice(0, 10) : '—'
}

function approvedBy(entry: TimesheetEntry) {
  if (entry.status === 'approved')
    return entry.reviewed_by?.full_name || entry.reviewed_by?.username || '—'

  return entry.approver ? `${entry.approver.full_name} (pending)` : 'Admin (pending)'
}
</script>

<template>
  <VContainer>
    <div class="text-h5 font-weight-medium">
      All Timesheets
    </div>
    <div class="text-body-2 text-medium-emphasis mb-3">
      Report only. Every submitted timesheet for staff in your team, laid out like the Excel multi-role record. Approve or query in Approvals.
    </div>

    <VAlert
      v-if="access && !access.can_view_team"
      type="info"
      variant="tonal"
      class="mb-4"
    >
      Only admins, and staff whose Firm Grade manages a team, can see this report. Your own lines are in Daily Timesheet.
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
        <VAutocomplete
          v-model="filterStaff"
          class="jm-field jm-field-wide"
          :items="staffOptions"
          label="Staff / Partner Name"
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
                <th>Status</th>
                <th>Staff / Partner Name</th>
                <th>Firm Grade / Position</th>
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
                <td>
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
                </td>
                <td>
                  {{ entry.staff?.full_name ?? '—' }}
                  <div class="text-caption text-medium-emphasis">
                    {{ entry.staff?.code }}
                  </div>
                  <div
                    v-if="enteredOnBehalfBy(entry)"
                    class="text-caption text-medium-emphasis"
                  >
                    Entered by {{ enteredOnBehalfBy(entry) }}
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
                <td>{{ dateOnly(entry.submitted_at) }}</td>
                <td>{{ approvedBy(entry) }}</td>
                <td>{{ entry.status === 'approved' ? dateOnly(entry.reviewed_at) : '—' }}</td>
                <td>{{ entry.hr_status?.label ?? '—' }}</td>
                <td>
                  <VChip
                    v-if="!entry.alerts.length"
                    size="small"
                    color="success"
                    variant="tonal"
                  >
                    Pass
                  </VChip>
                  <div
                    v-for="alert in entry.alerts"
                    v-else
                    :key="alert.code"
                    class="text-caption text-error"
                  >
                    {{ alert.message }}
                  </div>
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
      </VCard>
    </template>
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

.ts-table :deep(td.ts-desc),
.ts-table :deep(.ts-note) {
  white-space: normal;
  min-width: 220px;
}
</style>
