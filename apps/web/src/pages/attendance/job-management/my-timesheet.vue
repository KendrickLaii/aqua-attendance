<script setup lang="ts">
import { type JobListItem, listJobListItems } from '@/api/attendance/jobLists'
import { type Job, listAllJobs } from '@/api/attendance/jobs'
import {
  type MyTimesheet,
  type TimesheetAccess,
  type TimesheetEntry,
  type TimesheetHistoryTarget,
  deleteMyEntry,
  getMyTimesheet,
  getTimesheetAccess,
  submitMyEntries,
} from '@/api/attendance/timesheets'
import TimesheetEntryDialog from '@/components/attendance/jobManagement/TimesheetEntryDialog.vue'
import TimesheetHistoryDialog from '@/components/attendance/jobManagement/TimesheetHistoryDialog.vue'
import { useAutoClearAlerts } from '@/composables/useAutoClearAlert'
import { formatApiError } from '@/utils/formatApiDetail'
import { addDays, mondayOf, parseIsoDate } from '@/utils/shiftDisplay'
import {
  apiStatus,
  approvedByLabel,
  approverNames,
  hrReviewLabel,
  hrStatusColor,
  hrStatusLabel,
  onBehalfLabels,
  personName,
  personOption,
  timesheetCompliance,
  timesheetStatusColor,
  timesheetStatusLabel,
  timesheetWorkLabel,
  weekdayLabel,
} from '@/utils/timesheetDisplay'

definePage({ meta: {} })

const { ensureAccess } = useAttendanceAdminGate()
const toast = useToast()

const weekStart = ref(mondayOf(new Date()))
const weekEnd = computed(() => addDays(weekStart.value, 6))

const access = ref<TimesheetAccess | null>(null)
const staffId = ref<string | null>(null)
const sheet = ref<MyTimesheet | null>(null)
const lists = ref<JobListItem[]>([])
const jobs = ref<Job[]>([])

const loading = ref(true)
const loadError = ref('')
const notLinked = ref('')

useAutoClearAlerts(loadError)

const dialogOpen = ref(false)
const editingEntry = ref<TimesheetEntry | null>(null)
const submitting = ref(false)
const historyTarget = ref<TimesheetHistoryTarget | null>(null)

const deleteTarget = ref<TimesheetEntry | null>(null)
const deleteOpen = ref(false)
const deleting = ref(false)
const deleteError = ref('')

const entries = computed(() => sheet.value?.entries ?? [])
const editable = (e: TimesheetEntry) => e.status === 'draft' || e.status === 'queried'
const pendingCount = computed(() => entries.value.filter(editable).length)

const staffOptions = computed(() => (access.value?.staff ?? []).map(personOption))

/** Weeks outside the open one that still hold queried lines. */
const queriedWeeks = computed(() => {
  const counts = new Map<string, number>()
  for (const day of sheet.value?.queried_elsewhere ?? []) {
    const week = mondayOf(parseIsoDate(day))

    counts.set(week, (counts.get(week) ?? 0) + 1)
  }

  return [...counts].map(([week, count]) => ({ week, count }))
})

function reviewerLabel(entry: TimesheetEntry) {
  if (entry.status !== 'queried')
    return approvedByLabel(entry)
  if (entry.hr_status?.system_key === 'queried')
    return approverNames(entry)

  return `Queried by ${entry.reviewed_by_name || entry.reviewed_by?.full_name || approverNames(entry)}`
}

const canPickStaff = computed(() => staffOptions.value.length > 1)
const onBehalf = computed(() => !!staffId.value && staffId.value !== access.value?.own_staff_id)

/** null means "my own" so the API call matches a plain staff login. */
const targetStaffId = computed(() => (onBehalf.value ? staffId.value : null))

const thisWeek = computed(() => mondayOf(new Date()))
const lastWeek = computed(() => addDays(thisWeek.value, -7))

const summary = computed(() => {
  let total = 0
  let chargeable = 0
  let pie = 0
  let ot = 0
  let alerts = 0
  for (const e of entries.value) {
    total += e.total_hours
    ot += e.ot_hours
    alerts += e.alerts.length
    if (e.is_chargeable)
      chargeable += e.total_hours
    if (e.job?.entity_category === 'pie')
      pie += e.total_hours
  }

  return [
    { label: 'Total Logged Hours', value: total.toFixed(1) },
    { label: 'Chargeable Audit Hrs', value: chargeable.toFixed(1) },
    { label: 'PIE Engagement Hrs', value: pie.toFixed(1) },
    { label: 'Overtime (OT) Hrs', value: ot.toFixed(1) },
    { label: 'Chargeable Util. %', value: total ? `${Math.round((chargeable / total) * 100)}%` : '—' },
    { label: 'AFRC Alerts', value: String(alerts), color: alerts ? 'error' : undefined },
  ]
})

onMounted(async () => {
  if (!(await ensureAccess({ requireAdmin: false })))
    return
  await Promise.all([loadOptions(), loadAccess()])

  // Setting staffId already reloads through the watcher.
  if (!staffId.value)
    await loadSheet()
})

async function loadAccess() {
  try {
    access.value = await getTimesheetAccess()
    staffId.value = access.value.own_staff_id ?? access.value.staff[0]?.id ?? null
  }
  catch (e) {
    loadError.value = formatApiError(e, 'Could not check your access.')
  }
}

async function loadOptions() {
  try {
    const [items, activeJobs] = await Promise.all([
      listJobListItems(),
      listAllJobs({ status: 'active' }),
    ])

    lists.value = items
    jobs.value = activeJobs
  }
  catch (e) {
    loadError.value = formatApiError(e, 'Could not load lists and jobs.')
  }
}

async function loadSheet() {
  loading.value = true
  loadError.value = ''
  notLinked.value = ''
  if (!staffId.value) {
    sheet.value = null
    notLinked.value = 'Ask an admin to link a login account to your staff record first.'
    loading.value = false

    return
  }
  try {
    sheet.value = await getMyTimesheet(weekStart.value, weekEnd.value, targetStaffId.value)
  }
  catch (e) {
    const message = formatApiError(e, 'Failed to load the timesheet.')
    const status = e && typeof e === 'object' && 'statusCode' in e ? (e as { statusCode?: number }).statusCode : undefined
    if (status === 409)
      notLinked.value = message
    else
      loadError.value = message
  }
  finally {
    loading.value = false
  }
}

watch([weekStart, staffId], () => loadSheet())

function shiftWeek(days: number) {
  weekStart.value = addDays(weekStart.value, days)
}

function onPickDate(value: string) {
  if (value)
    weekStart.value = mondayOf(parseIsoDate(value))
}

function openCreate() {
  editingEntry.value = null
  dialogOpen.value = true
}

function openEdit(entry: TimesheetEntry) {
  editingEntry.value = entry
  dialogOpen.value = true
}

function askDelete(entry: TimesheetEntry) {
  deleteTarget.value = entry
  deleteError.value = ''
  deleteOpen.value = true
}

async function confirmDelete() {
  if (!deleteTarget.value)
    return
  deleting.value = true
  try {
    await deleteMyEntry(deleteTarget.value.id, targetStaffId.value)
    deleteOpen.value = false
    await loadSheet()
  }
  catch (e) {
    deleteError.value = formatApiError(e, 'Could not delete the line.')
  }
  finally {
    deleting.value = false
  }
}

async function submitWeek() {
  submitting.value = true
  try {
    const submitted = await submitMyEntries(weekStart.value, weekEnd.value, targetStaffId.value)

    toast.show(`${submitted.length} line${submitted.length === 1 ? '' : 's'} submitted`)
    await loadSheet()
  }
  catch (e) {
    if (apiStatus(e) === 409)
      await loadSheet()
    loadError.value = formatApiError(e, 'Could not submit.')
  }
  finally {
    submitting.value = false
  }
}
</script>

<template>
  <VContainer>
    <div class="text-h5 font-weight-medium">
      Daily Timesheet
    </div>
    <VCard
      v-if="access && staffId"
      variant="outlined"
      class="pa-4 mb-4"
    >
      <div class="text-subtitle-2 mb-1">
        Staff details
      </div>
      <p class="text-caption text-medium-emphasis mb-3">
        <template v-if="canPickStaff">
          Pick the staff member. The other fields come from Staff Management; an admin changes Firm Grade and Primary Approver there.
          You can open and fill in timesheets for staff in your team.
        </template>
        <template v-else>
          Your details come from Staff Management. An admin changes Firm Grade and Primary Approver there.
        </template>
      </p>
      <VRow class="dense-form-row">
        <VCol
          cols="12"
          sm="6"
          md="4"
        >
          <VAutocomplete
            v-model="staffId"
            :items="staffOptions"
            label="Staff / Partner Name"
            :readonly="!canPickStaff"
            :menu-icon="canPickStaff ? undefined : ''"
          />
        </VCol>
        <VCol
          cols="12"
          sm="6"
          md="2"
        >
          <VTextField
            :model-value="sheet?.staff.code ?? ''"
            label="Staff / Partner ID"
            readonly
          />
        </VCol>
        <VCol
          cols="12"
          sm="6"
          md="2"
        >
          <VTextField
            :model-value="sheet?.staff.audit_grade ?? '—'"
            label="Firm Grade"
            readonly
          />
        </VCol>
        <VCol
          cols="12"
          sm="6"
          md="2"
        >
          <VTextField
            :model-value="sheet?.staff.default_approver ?? '—'"
            :title="sheet?.staff.default_approver ?? ''"
            label="Primary Approver"
            readonly
          />
        </VCol>
        <VCol
          cols="12"
          sm="6"
          md="2"
        >
          <VTextField
            :model-value="sheet ? `${sheet.standard_day_hours} h` : ''"
            label="Standard Day"
            readonly
          />
        </VCol>
      </VRow>
      <VAlert
        v-if="onBehalf"
        type="info"
        variant="tonal"
        density="compact"
        class="mt-2"
      >
        You are filling in {{ sheet ? personName(sheet.staff) : 'this' }}'s timesheet. Lines you add, edit or submit are marked with your name.
      </VAlert>
    </VCard>
    <div
      v-if="sheet"
      class="jm-toolbar mb-4"
    >
      <VBtn
        icon="ri-arrow-left-s-line"
        variant="text"
        aria-label="Previous week"
        @click="shiftWeek(-7)"
      />
      <VTextField
        :model-value="weekStart"
        type="date"
        label="Week of"
        density="compact"
        hide-details
        style="max-width: 170px;"
        @update:model-value="onPickDate"
      />
      <VBtn
        icon="ri-arrow-right-s-line"
        variant="text"
        aria-label="Next week"
        @click="shiftWeek(7)"
      />
      <VChip
        size="small"
        :color="weekStart === thisWeek ? 'primary' : undefined"
        :variant="weekStart === thisWeek ? 'flat' : 'tonal'"
        @click="weekStart = thisWeek"
      >
        This week
      </VChip>
      <VChip
        size="small"
        :color="weekStart === lastWeek ? 'primary' : undefined"
        :variant="weekStart === lastWeek ? 'flat' : 'tonal'"
        @click="weekStart = lastWeek"
      >
        Last week
      </VChip>
      <VSpacer />
      <VBtn
        variant="text"
        prepend-icon="ri-history-line"
        @click="historyTarget = { title: `${personName(sheet.staff)} · ${weekStart} to ${weekEnd}`, dateFrom: weekStart, dateTo: weekEnd, staffUnitId: targetStaffId }"
      >
        Week history
      </VBtn>
      <VBtn
        color="primary"
        variant="tonal"
        prepend-icon="ri-add-line"
        @click="openCreate"
      >
        Add row
      </VBtn>
      <VBtn
        color="primary"
        prepend-icon="ri-send-plane-line"
        :disabled="!pendingCount"
        :loading="submitting"
        @click="submitWeek"
      >
        Submit week ({{ pendingCount }})
      </VBtn>
    </div>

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

    <template v-if="sheet">
      <VAlert
        v-if="queriedWeeks.length"
        type="warning"
        variant="tonal"
        class="mb-4"
      >
        <div class="d-flex flex-wrap align-center gap-2">
          <span>Queried lines in other weeks need attention:</span>
          <VBtn
            v-for="item in queriedWeeks"
            :key="item.week"
            size="small"
            color="warning"
            variant="outlined"
            @click="weekStart = item.week"
          >
            Week of {{ item.week }} ({{ item.count }})
          </VBtn>
        </div>
      </VAlert>
      <VRow class="mb-2">
        <VCol
          v-for="card in summary"
          :key="card.label"
          cols="6"
          sm="4"
          md="2"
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
                <th>Approver</th>
                <th>HR Review</th>
                <th>Work Date</th>
                <th>Time Category</th>
                <th>Engagement / Activity ID</th>
                <th>Role on Engagement</th>
                <th>Audit Phase (AFRC Annex D)</th>
                <th>Work Performed / WP Ref</th>
                <th class="text-end">
                  Normal Hours
                </th>
                <th class="text-end">
                  Overtime (OT) Hours
                </th>
                <th class="text-end">
                  Total Actual Hours
                </th>
                <th>AFRC Compliance Check</th>
                <th class="text-end" />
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
                    v-if="entry.status === 'queried' && entry.review_note"
                    class="text-caption text-warning ts-note"
                  >
                    {{ entry.review_note }}
                  </div>
                  <div
                    v-if="entry.status === 'queried' && entry.hr_note"
                    class="text-caption text-warning ts-note"
                  >
                    HR: {{ entry.hr_note }}
                  </div>
                  <div
                    v-for="label in onBehalfLabels(entry)"
                    :key="label"
                    class="text-caption text-medium-emphasis"
                  >
                    {{ label }}
                  </div>
                </td>
                <td>{{ reviewerLabel(entry) }}</td>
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
                </td>
                <td>
                  {{ weekdayLabel(entry.work_date) }}
                  <div class="text-caption text-medium-emphasis">
                    {{ entry.work_date }}
                  </div>
                </td>
                <td>{{ entry.category?.label }}</td>
                <td>
                  {{ timesheetWorkLabel(entry) }}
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
                <td class="text-end font-weight-medium">
                  {{ entry.total_hours.toFixed(1) }}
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
                <td class="text-end text-no-wrap">
                  <VBtn
                    icon="ri-history-line"
                    variant="text"
                    size="small"
                    title="History"
                    aria-label="History"
                    @click="historyTarget = { title: `${entry.work_date} · ${timesheetWorkLabel(entry)}`, entryId: entry.id }"
                  />
                  <template v-if="editable(entry)">
                    <VBtn
                      icon="ri-pencil-line"
                      variant="text"
                      size="small"
                      aria-label="Edit"
                      @click="openEdit(entry)"
                    />
                    <VBtn
                      icon="ri-delete-bin-line"
                      variant="text"
                      size="small"
                      color="error"
                      aria-label="Delete"
                      @click="askDelete(entry)"
                    />
                  </template>
                </td>
              </tr>
              <tr v-if="!entries.length && !loading">
                <td
                  colspan="14"
                  class="text-center text-medium-emphasis py-8"
                >
                  No time recorded for {{ weekStart }} to {{ weekEnd }}.
                </td>
              </tr>
            </tbody>
          </VTable>
        </div>
      </VCard>
    </template>

    <TimesheetEntryDialog
      v-model="dialogOpen"
      :editing-entry="editingEntry"
      :default-date="editingEntry?.work_date ?? weekStart"
      :lists="lists"
      :jobs="jobs"
      :staff-unit-id="targetStaffId"
      @saved="loadSheet"
      @list-created="item => lists.push(item)"
    />

    <AttendanceConfirmDialog
      v-model="deleteOpen"
      title="Delete this line?"
      :loading="deleting"
      :error="deleteError"
      @confirm="confirmDelete"
      @cancel="deleteOpen = false"
      @clear-error="deleteError = ''"
    >
      {{ deleteTarget?.work_date }} · {{ deleteTarget ? timesheetWorkLabel(deleteTarget) : '' }} · {{ deleteTarget?.total_hours }} h
    </AttendanceConfirmDialog>
    <TimesheetHistoryDialog
      :target="historyTarget"
      @close="historyTarget = null"
    />
  </VContainer>
</template>

<style scoped lang="scss">
@use "@/components/attendance/jobManagement/job-tables.scss";
.jm-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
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

.ts-note {
  min-width: 8rem;
  max-width: 14rem;
  white-space: normal;
}
</style>
