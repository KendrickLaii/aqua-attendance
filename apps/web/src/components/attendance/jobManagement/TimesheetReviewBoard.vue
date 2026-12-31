<script setup lang="ts">
import DateRangePresets from '@/components/attendance/jobManagement/DateRangePresets.vue'
import TimesheetHistoryDialog from '@/components/attendance/jobManagement/TimesheetHistoryDialog.vue'
import {
  type TimesheetAccess,
  type TimesheetEntry,
  type TimesheetHistoryTarget,
  type TimesheetReportSummary,
  type TimesheetStatus,
  approveEntries,
  getTimesheetAccess,
  getTimesheetReport,
  queryEntries,
  reopenEntries,
} from '@/api/attendance/timesheets'
import { useAutoClearAlerts } from '@/composables/useAutoClearAlert'
import { useJobFilterOptions } from '@/composables/useJobFilterOptions'
import { formatApiError } from '@/utils/formatApiDetail'
import {
  apiStatus,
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

defineProps<{
  title: string
  hint: string
}>()

const PAGE_SIZE = 100

const { authStore, ensureAccess } = useAttendanceAdminGate()
const toast = useToast()
const isAdmin = computed(() => authStore.isAdmin)

const view = ref<'mine' | 'team'>('mine')
const statusFilter = ref<TimesheetStatus | 'any'>('submitted')
const dateFrom = ref('')
const dateTo = ref('')
const filterRole = ref('')
const filterGrade = ref('')
const filterStaff = ref('')
const filterTeam = ref('')
const access = ref<TimesheetAccess | null>(null)

const entries = ref<TimesheetEntry[]>([])
const summary = ref<TimesheetReportSummary | null>(null)
const page = ref(1)
const selected = ref<string[]>([])
const loading = ref(true)
const loadError = ref('')
const conflict = ref('')
const notLinked = ref('')
const historyTarget = ref<TimesheetHistoryTarget | null>(null)

useAutoClearAlerts(loadError)

const { roleOptions, gradeOptions, loadFilterOptions } = useJobFilterOptions(message => {
  loadError.value = message
})

type Action = 'approve' | 'query' | 'reopen'

const ACTIONS: Record<Action, { title: string; save: string; done: string; label: string; missing: string; help: string }> = {
  approve: { title: 'Approve lines', save: 'Approve', done: 'approved', label: 'Note (optional)', missing: '', help: '' },
  query: { title: 'Query lines', save: 'Send query', done: 'queried', label: 'What needs to change?', missing: 'Say what needs to change.', help: 'The staff member can edit and submit again.' },
  reopen: { title: 'Reopen approved lines', save: 'Reopen', done: 'reopened', label: 'Why are these lines reopened?', missing: 'Say why these lines are reopened.', help: 'They go back to the staff member for correction and need approval again. Any HR verification is cleared.' },
}

const actionOpen = ref(false)
const action = ref<Action>('approve')
const note = ref('')
const acting = ref(false)
const actionError = ref('')

const viewOptions = [
  { title: 'My teams', value: 'team' as const },
  { title: 'Assigned to me', value: 'mine' as const },
]

const staffOptions = computed(() => [
  { title: 'All staff', value: '' },
  ...(access.value?.report_staff ?? []).map(personOption),
])

const teamOptions = computed(() => [
  { title: 'All Teams', value: '' },
  ...(access.value?.teams ?? []).map(team => ({ title: team.name, value: team.id })),
])

const statusOptions: { title: string; value: TimesheetStatus | 'any' }[] = [
  { title: 'Waiting for review', value: 'submitted' },
  { title: 'Queried', value: 'queried' },
  { title: 'Approved', value: 'approved' },
  { title: 'All statuses', value: 'any' },
]

const reopening = computed(() => statusFilter.value === 'approved')
const selectableStatus = computed(() => reopening.value ? 'approved' : 'submitted')
const reviewable = computed(() => entries.value.filter(e => e.status === selectableStatus.value))
const canAct = computed(() => reviewable.value.length > 0)
const allSelected = computed(() => canAct.value && selected.value.length === reviewable.value.length)
const totalPages = computed(() => Math.max(1, Math.ceil((summary.value?.line_count ?? 0) / PAGE_SIZE)))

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
  if (isAdmin.value)
    view.value = 'team'
  else
    await loadQueue()
})

let requestId = 0

async function loadQueue() {
  const current = ++requestId

  loading.value = true
  loadError.value = ''
  notLinked.value = ''
  selected.value = []
  try {
    const result = await getTimesheetReport({
      scope: view.value,
      status: statusFilter.value,
      date_from: dateFrom.value || undefined,
      date_to: dateTo.value || undefined,
      role_id: filterRole.value || undefined,
      audit_grade_id: filterGrade.value || undefined,
      staff_unit_id: filterStaff.value || undefined,
      location_id: filterTeam.value || undefined,
      page: page.value,
      page_size: PAGE_SIZE,
    })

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

    const message = formatApiError(e, 'Failed to load the review list.')
    const status = apiStatus(e)
    if (status === 409 && view.value === 'mine' && isAdmin.value)
      view.value = 'team'
    else if (status === 409 && view.value === 'mine')
      notLinked.value = message
    else
      loadError.value = message
  }
  finally {
    if (current === requestId)
      loading.value = false
  }
}

watch([view, statusFilter, dateFrom, dateTo, filterRole, filterGrade, filterStaff, filterTeam], () => {
  page.value = 1
  conflict.value = ''
  loadQueue()
})

function toggleAll(value: boolean | null) {
  selected.value = value ? reviewable.value.map(e => e.id) : []
}

function openAction(kind: Action) {
  action.value = kind
  note.value = ''
  actionError.value = ''
  conflict.value = ''
  actionOpen.value = true
}

async function confirmAction() {
  const trimmed = note.value.trim()
  const chosen = ACTIONS[action.value]
  if (chosen.missing && !trimmed) {
    actionError.value = chosen.missing

    return
  }
  acting.value = true
  try {
    const done = action.value === 'approve'
      ? await approveEntries(selected.value, trimmed || null)
      : action.value === 'query'
        ? await queryEntries(selected.value, trimmed)
        : await reopenEntries(selected.value, trimmed)

    actionOpen.value = false
    toast.show(`${done.length} line${done.length === 1 ? '' : 's'} ${chosen.done}`)
    await loadQueue()
  }
  catch (e) {
    const message = formatApiError(e, 'Could not save the review.')
    if (apiStatus(e) === 409) {
      actionOpen.value = false
      await loadQueue()
      conflict.value = `${message} The list has been refreshed.`
    }
    else {
      actionError.value = message
    }
  }
  finally {
    acting.value = false
  }
}

function openHistory(entry: TimesheetEntry) {
  historyTarget.value = { title: `${personName(entry.staff)} · ${entry.work_date}`, entryId: entry.id }
}
</script>

<template>
  <VContainer>
    <div class="text-h5 font-weight-medium">
      {{ title }}
    </div>
    <div class="text-body-2 text-medium-emphasis mb-1">
      {{ hint }}
    </div>
    <div class="text-body-2 text-medium-emphasis mb-3">
      {{ summary?.line_count ?? 0 }} lines · {{ (summary?.total_hours ?? 0).toFixed(1) }} h · {{ summary?.alert_count ?? 0 }} alerts
    </div>
    <VBtnToggle
      v-if="isAdmin"
      v-model="view"
      class="jm-view-toggle mb-3"
      mandatory
      density="compact"
      color="primary"
      variant="outlined"
      divided
    >
      <VBtn
        v-for="option in viewOptions"
        :key="option.value"
        :value="option.value"
      >
        {{ option.title }}
      </VBtn>
    </VBtnToggle>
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
        v-if="staffOptions.length > 1"
        v-model="filterStaff"
        class="jm-field jm-field-wide"
        :items="staffOptions"
        label="Staff / Partner Name"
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
        clearable
      />
      <VTextField
        v-model="dateTo"
        class="jm-field"
        type="date"
        label="To"
        density="compact"
        hide-details
        clearable
      />
    </div>
    <DateRangePresets
      v-model:from="dateFrom"
      v-model:to="dateTo"
      class="mb-4"
    />
    <p
      v-if="isAdmin"
      class="text-caption text-medium-emphasis mb-3"
    >
      {{ view === 'team'
        ? 'Every timesheet in your teams. HR verification is done on the HR Review page.'
        : 'Only timesheets that name you as the approver.' }}
    </p>

    <VAlert
      v-if="notLinked"
      type="info"
      variant="tonal"
      class="mb-4"
    >
      {{ notLinked }}
    </VAlert>
    <VAlert
      v-if="conflict"
      type="warning"
      variant="tonal"
      class="mb-4"
      closable
      @click:close="conflict = ''"
    >
      {{ conflict }}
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

    <div
      v-if="canAct"
      class="d-flex flex-wrap gap-2 mb-3"
    >
      <VBtn
        v-if="reopening"
        color="warning"
        variant="tonal"
        prepend-icon="ri-arrow-go-back-line"
        :disabled="!selected.length"
        @click="openAction('reopen')"
      >
        Reopen ({{ selected.length }})
      </VBtn>
      <template v-else>
        <VBtn
          color="success"
          prepend-icon="ri-check-line"
          :disabled="!selected.length"
          @click="openAction('approve')"
        >
          Approve ({{ selected.length }})
        </VBtn>
        <VBtn
          color="warning"
          variant="tonal"
          prepend-icon="ri-question-line"
          :disabled="!selected.length"
          @click="openAction('query')"
        >
          Query ({{ selected.length }})
        </VBtn>
      </template>
    </div>

    <p
      v-else-if="statusFilter === 'any' && entries.some(e => e.status === 'approved')"
      class="text-caption text-medium-emphasis mb-3"
    >
      To reopen approved lines, set Status to Approved.
    </p>

    <VCard :loading="loading">
      <div class="ts-table-scroll">
        <VTable class="ts-table jm-data">
          <thead>
            <tr>
              <th v-if="canAct">
                <VCheckbox
                  :model-value="allSelected"
                  density="compact"
                  hide-details
                  aria-label="Select all"
                  @update:model-value="toggleAll"
                />
              </th>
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
              <td v-if="canAct">
                <VCheckbox
                  v-if="entry.status === selectableStatus"
                  v-model="selected"
                  :value="entry.id"
                  density="compact"
                  hide-details
                  :aria-label="`Select ${entry.work_date}`"
                />
              </td>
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
                  @click="openHistory(entry)"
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
              </td>
            </tr>
            <tr v-if="!entries.length && !loading">
              <td
                :colspan="canAct ? 24 : 23"
                class="text-center text-medium-emphasis py-8"
              >
                Nothing to show.
              </td>
            </tr>
          </tbody>
        </VTable>
      </div>
      <div
        v-if="totalPages > 1"
        class="d-flex flex-wrap align-center justify-space-between gap-2 pa-3"
      >
        <span class="text-caption text-medium-emphasis">Page {{ page }} of {{ totalPages }} · totals above cover every page</span>
        <VPagination
          v-model="page"
          :length="totalPages"
          :total-visible="5"
          density="compact"
          @update:model-value="loadQueue"
        />
      </div>
    </VCard>

    <AttendanceFormDialog
      v-model="actionOpen"
      :title="ACTIONS[action].title"
      :save-label="ACTIONS[action].save"
      :saving="acting"
      :error="actionError"
      @save="confirmAction"
      @cancel="actionOpen = false"
      @clear-error="actionError = ''"
    >
      <p class="text-body-2 mb-3">
        {{ selected.length }} line{{ selected.length === 1 ? '' : 's' }} selected.
        {{ ACTIONS[action].help }}
      </p>
      <VTextarea
        v-model="note"
        :label="ACTIONS[action].label"
        maxlength="2000"
        rows="3"
        auto-grow
      />
    </AttendanceFormDialog>
    <TimesheetHistoryDialog
      :target="historyTarget"
      @close="historyTarget = null"
    />
  </VContainer>
</template>

<style scoped lang="scss">
@use "@/components/attendance/jobManagement/job-tables.scss";
.jm-view-toggle.v-btn-group {
  width: fit-content;
  max-width: 100%;
  block-size: auto;
  padding: 4px;

  :deep(.v-btn.v-btn--density-compact) {
    flex: 0 0 auto;
    max-inline-size: none;
    inline-size: auto !important;
    block-size: auto !important;
    min-block-size: 36px;
    padding-inline: 16px !important;
    white-space: nowrap;
    text-transform: none !important;
    letter-spacing: normal;
    font-weight: 500;
  }

  :deep(.v-btn--active) {
    background: rgb(var(--v-theme-primary)) !important;
    color: #fff !important;
  }

  :deep(.v-btn--active .v-btn__content) {
    color: #fff !important;
  }

  :deep(.v-btn--active .v-btn__overlay) {
    opacity: 0;
  }
}

.jm-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
}

.jm-field {
  flex: 1 1 180px;
  max-width: 240px;
  min-width: 160px;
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
