<script setup lang="ts">
import { type JobListItem, listJobListItems } from '@/api/attendance/jobLists'
import DateRangePresets from '@/components/attendance/jobManagement/DateRangePresets.vue'
import JobListField from '@/components/attendance/jobManagement/JobListField.vue'
import {
  type TimesheetEntry,
  type TimesheetStatus,
  approveEntries,
  getReviewQueue,
  queryEntries,
  setEntryHrStatus,
} from '@/api/attendance/timesheets'
import { useAutoClearAlerts } from '@/composables/useAutoClearAlert'
import { formatApiError } from '@/utils/formatApiDetail'
import {
  approvedByLabel,
  dateOnly,
  enteredOnBehalfBy,
  timesheetStatusColor,
  timesheetStatusLabel,
  weekdayLabel,
} from '@/utils/timesheetDisplay'

defineProps<{
  title: string
  hint: string
}>()

const { authStore, ensureAccess } = useAttendanceAdminGate()
const toast = useToast()
const isAdmin = computed(() => authStore.isAdmin)

const view = ref<'mine' | 'all'>('mine')
const statusFilter = ref<TimesheetStatus | 'any'>('submitted')
const dateFrom = ref('')
const dateTo = ref('')

const entries = ref<TimesheetEntry[]>([])
const hrStatuses = ref<JobListItem[]>([])
const selected = ref<string[]>([])
const loading = ref(true)
const loadError = ref('')
const notLinked = ref('')

useAutoClearAlerts(loadError)

const actionOpen = ref(false)
const action = ref<'approve' | 'query'>('approve')
const note = ref('')
const acting = ref(false)
const actionError = ref('')

const viewOptions = [
  { title: 'My teams', value: 'all' as const },
  { title: 'Assigned to me', value: 'mine' as const },
]

const statusOptions: { title: string; value: TimesheetStatus | 'any' }[] = [
  { title: 'Waiting for review', value: 'submitted' },
  { title: 'Queried', value: 'queried' },
  { title: 'Approved', value: 'approved' },
  { title: 'All statuses', value: 'any' },
]

const reviewable = computed(() => entries.value.filter(e => e.status === 'submitted'))
const canAct = computed(() => reviewable.value.length > 0)
const allSelected = computed(() => canAct.value && selected.value.length === reviewable.value.length)
const totalHours = computed(() => entries.value.reduce((sum, e) => sum + e.total_hours, 0))
const alertCount = computed(() => entries.value.reduce((sum, e) => sum + e.alerts.length, 0))

const hrOptions = computed(() => hrStatuses.value
  .filter(item => item.is_active)
  .map(item => ({ title: item.label, value: item.id })))

onMounted(async () => {
  if (!(await ensureAccess({ requireAdmin: false })))
    return
  if (isAdmin.value) {
    view.value = 'all'
    await loadHrStatuses()
  }
  else {
    await loadQueue()
  }
})

async function loadHrStatuses() {
  try {
    hrStatuses.value = await listJobListItems({ list_key: 'hr_status' })
  }
  catch (e) {
    loadError.value = formatApiError(e, 'Could not load HR statuses.')
  }
}

async function loadQueue() {
  loading.value = true
  loadError.value = ''
  notLinked.value = ''
  selected.value = []
  try {
    entries.value = await getReviewQueue({
      scope: view.value,
      status: statusFilter.value,
      date_from: dateFrom.value || undefined,
      date_to: dateTo.value || undefined,
    })
  }
  catch (e) {
    entries.value = []

    const message = formatApiError(e, 'Failed to load the review list.')
    const status = e && typeof e === 'object' && 'statusCode' in e ? (e as { statusCode?: number }).statusCode : undefined
    if (status === 409 && view.value === 'mine' && isAdmin.value)
      view.value = 'all'
    else if (status === 409 && view.value === 'mine')
      notLinked.value = message
    else
      loadError.value = message
  }
  finally {
    loading.value = false
  }
}

watch([view, statusFilter, dateFrom, dateTo], () => loadQueue())

function toggleAll(value: boolean | null) {
  selected.value = value ? reviewable.value.map(e => e.id) : []
}

function openAction(kind: 'approve' | 'query') {
  action.value = kind
  note.value = ''
  actionError.value = ''
  actionOpen.value = true
}

async function confirmAction() {
  const trimmed = note.value.trim()
  if (action.value === 'query' && !trimmed) {
    actionError.value = 'Say what needs to change.'

    return
  }
  acting.value = true
  try {
    const done = action.value === 'approve'
      ? await approveEntries(selected.value, trimmed || null)
      : await queryEntries(selected.value, trimmed)

    actionOpen.value = false
    toast.show(`${done.length} line${done.length === 1 ? '' : 's'} ${action.value === 'approve' ? 'approved' : 'queried'}`)
    await loadQueue()
  }
  catch (e) {
    actionError.value = formatApiError(e, 'Could not save the review.')
  }
  finally {
    acting.value = false
  }
}

async function changeHrStatus(entry: TimesheetEntry, value: string | null) {
  try {
    const updated = await setEntryHrStatus(entry.id, value)

    entries.value = entries.value.map(e => (e.id === updated.id ? updated : e))
  }
  catch (e) {
    loadError.value = formatApiError(e, 'Could not set the HR status.')
  }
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
      {{ entries.length }} lines · {{ totalHours.toFixed(1) }} h · {{ alertCount }} alerts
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
      {{ view === 'all'
        ? 'Every timesheet in your teams. Mark HR / Admin Verified here.'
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
    </div>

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
              <td v-if="canAct">
                <VCheckbox
                  v-if="entry.status === 'submitted'"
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
              <td>{{ approvedByLabel(entry) }}</td>
              <td>{{ entry.status === 'approved' ? dateOnly(entry.reviewed_at) : '—' }}</td>
              <td>
                <JobListField
                  v-if="isAdmin"
                  :model-value="entry.hr_status_id"
                  :items="hrOptions"
                  list-key="hr_status"
                  label=""
                  placeholder="HR / Admin"
                  density="compact"
                  hide-details
                  clearable
                  @update:model-value="value => changeHrStatus(entry, value)"
                  @created="item => hrStatuses.push(item)"
                />
                <template v-else>
                  {{ entry.hr_status?.label ?? '—' }}
                </template>
              </td>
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
                :colspan="canAct ? 24 : 23"
                class="text-center text-medium-emphasis py-8"
              >
                Nothing to show.
              </td>
            </tr>
          </tbody>
        </VTable>
      </div>
    </VCard>

    <AttendanceFormDialog
      v-model="actionOpen"
      :title="action === 'approve' ? 'Approve lines' : 'Query lines'"
      :save-label="action === 'approve' ? 'Approve' : 'Send query'"
      :saving="acting"
      :error="actionError"
      @save="confirmAction"
      @cancel="actionOpen = false"
      @clear-error="actionError = ''"
    >
      <p class="text-body-2 mb-3">
        {{ selected.length }} line{{ selected.length === 1 ? '' : 's' }} selected.
        {{ action === 'query' ? 'The staff member can edit and submit again.' : '' }}
      </p>
      <VTextarea
        v-model="note"
        :label="action === 'approve' ? 'Note (optional)' : 'What needs to change?'"
        rows="3"
        auto-grow
      />
    </AttendanceFormDialog>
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

.ts-table :deep(td.ts-desc) {
  white-space: normal;
  min-width: 220px;
}

.ts-table :deep(td.col-status .ts-note) {
  display: block;
  max-width: 7.5rem;
  white-space: normal;
}
</style>
