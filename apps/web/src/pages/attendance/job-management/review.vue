<script setup lang="ts">
import { type JobListItem, listJobListItems } from '@/api/attendance/jobLists'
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
import { timesheetStatusColor, timesheetStatusLabel, weekdayLabel } from '@/utils/timesheetDisplay'

definePage({ meta: {} })

const { authStore, ensureAccess } = useAttendanceAdminGate()
const toast = useToast()
const isAdmin = computed(() => authStore.isAdmin)

const scope = ref<'mine' | 'all'>('mine')
const statusFilter = ref<TimesheetStatus>('submitted')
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

const statusOptions: { title: string; value: TimesheetStatus }[] = [
  { title: 'Waiting for review', value: 'submitted' },
  { title: 'Queried', value: 'queried' },
  { title: 'Approved', value: 'approved' },
]

const reviewable = computed(() => entries.value.filter(e => e.status === 'submitted'))
const allSelected = computed(() => reviewable.value.length > 0 && selected.value.length === reviewable.value.length)
const totalHours = computed(() => entries.value.reduce((sum, e) => sum + e.total_hours, 0))
const alertCount = computed(() => entries.value.reduce((sum, e) => sum + e.alerts.length, 0))

const hrOptions = computed(() => hrStatuses.value
  .filter(item => item.is_active)
  .map(item => ({ title: item.label, value: item.id })))

onMounted(async () => {
  if (!(await ensureAccess({ requireAdmin: false })))
    return
  if (isAdmin.value)
    await loadHrStatuses()
  await loadQueue()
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
      scope: scope.value,
      status: statusFilter.value,
      date_from: dateFrom.value || undefined,
      date_to: dateTo.value || undefined,
    })
  }
  catch (e) {
    entries.value = []

    const message = formatApiError(e, 'Failed to load the review list.')
    const status = e && typeof e === 'object' && 'statusCode' in e ? (e as { statusCode?: number }).statusCode : undefined
    if (status === 409 && scope.value === 'mine')
      notLinked.value = isAdmin.value ? `${message} Switch to All lines to review your teams.` : message
    else
      loadError.value = message
  }
  finally {
    loading.value = false
  }
}

watch([scope, statusFilter, dateFrom, dateTo], () => loadQueue())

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

function workLabel(entry: TimesheetEntry) {
  if (entry.job)
    return `${entry.job.code} · ${entry.job.client?.full_name ?? ''}`

  return entry.activity ? `${entry.activity.code} · ${entry.activity.label}` : '—'
}
</script>

<template>
  <VContainer>
    <VRow
      class="mb-2"
      align="center"
    >
      <VCol
        cols="12"
        md="4"
      >
        <div class="text-h5 font-weight-medium">
          Review
        </div>
        <div class="text-body-2 text-medium-emphasis">
          {{ entries.length }} lines · {{ totalHours.toFixed(1) }} h · {{ alertCount }} alerts
        </div>
      </VCol>
      <VCol
        cols="12"
        md="8"
        class="d-flex flex-wrap justify-md-end align-center gap-2"
      >
        <VBtnToggle
          v-if="isAdmin"
          v-model="scope"
          mandatory
          density="compact"
          variant="outlined"
          color="primary"
        >
          <VBtn value="mine">
            Assigned to me
          </VBtn>
          <VBtn value="all">
            All lines
          </VBtn>
        </VBtnToggle>
        <VSelect
          v-model="statusFilter"
          :items="statusOptions"
          label="Status"
          density="compact"
          hide-details
          style="max-width: 200px;"
        />
        <VTextField
          v-model="dateFrom"
          type="date"
          label="From"
          density="compact"
          hide-details
          clearable
          style="max-width: 170px;"
        />
        <VTextField
          v-model="dateTo"
          type="date"
          label="To"
          density="compact"
          hide-details
          clearable
          style="max-width: 170px;"
        />
      </VCol>
    </VRow>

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
      v-if="statusFilter === 'submitted'"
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
        <VTable class="ts-table">
          <thead>
            <tr>
              <th v-if="statusFilter === 'submitted'">
                <VCheckbox
                  :model-value="allSelected"
                  :disabled="!reviewable.length"
                  density="compact"
                  hide-details
                  aria-label="Select all"
                  @update:model-value="toggleAll"
                />
              </th>
              <th>Staff</th>
              <th>Date</th>
              <th>Job / activity</th>
              <th>Role</th>
              <th>Phase</th>
              <th>Work performed</th>
              <th class="text-end">
                Normal
              </th>
              <th class="text-end">
                OT
              </th>
              <th>Status</th>
              <th>Checks</th>
              <th v-if="isAdmin">
                HR status
              </th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="entry in entries"
              :key="entry.id"
            >
              <td v-if="statusFilter === 'submitted'">
                <VCheckbox
                  v-model="selected"
                  :value="entry.id"
                  density="compact"
                  hide-details
                  :aria-label="`Select ${entry.work_date}`"
                />
              </td>
              <td>
                {{ entry.staff?.full_name ?? '—' }}
                <div class="text-caption text-medium-emphasis">
                  {{ entry.staff?.code }} · Approver: {{ entry.approver?.full_name ?? 'Admin' }}
                </div>
              </td>
              <td>
                {{ weekdayLabel(entry.work_date) }}
                <div class="text-caption text-medium-emphasis">
                  {{ entry.work_date }}
                </div>
              </td>
              <td>
                {{ workLabel(entry) }}
                <div
                  v-if="entry.job"
                  class="text-caption text-medium-emphasis"
                >
                  {{ entry.job.engagement }}
                </div>
              </td>
              <td>{{ entry.role?.label ?? '—' }}</td>
              <td>{{ entry.phase?.label ?? '—' }}</td>
              <td class="ts-desc">
                {{ entry.description ?? '' }}
              </td>
              <td class="text-end">
                {{ entry.normal_hours.toFixed(1) }}
              </td>
              <td class="text-end">
                {{ entry.ot_hours.toFixed(1) }}
              </td>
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
              <td v-if="isAdmin">
                <VSelect
                  :model-value="entry.hr_status_id"
                  :items="hrOptions"
                  density="compact"
                  hide-details
                  clearable
                  placeholder="—"
                  style="min-width: 160px;"
                  @update:model-value="value => changeHrStatus(entry, value)"
                />
              </td>
            </tr>
            <tr v-if="!entries.length && !loading">
              <td
                colspan="12"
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
.ts-table-scroll {
  overflow-x: auto;
}

.ts-table :deep(thead th),
.ts-table :deep(tbody td) {
  vertical-align: top;
  white-space: nowrap;
}

.ts-table :deep(td.ts-desc),
.ts-table :deep(.ts-note) {
  white-space: normal;
  min-width: 220px;
}
</style>
