<script setup lang="ts">
import { type JobListItem, listJobListItems } from '@/api/attendance/jobLists'
import { type Job, listAllJobs } from '@/api/attendance/jobs'
import {
  type MyTimesheet,
  type TimesheetEntry,
  deleteMyEntry,
  getMyTimesheet,
  submitMyEntries,
  updateMyProfile,
} from '@/api/attendance/timesheets'
import { type Unit, listAllUnits } from '@/api/attendance/units'
import JobListField from '@/components/attendance/jobManagement/JobListField.vue'
import TimesheetEntryDialog from '@/components/attendance/jobManagement/TimesheetEntryDialog.vue'
import { useAutoClearAlerts } from '@/composables/useAutoClearAlert'
import { formatApiError } from '@/utils/formatApiDetail'
import { addDays, mondayOf, parseIsoDate } from '@/utils/shiftDisplay'
import { timesheetStatusColor, timesheetStatusLabel, weekdayLabel } from '@/utils/timesheetDisplay'

definePage({ meta: {} })

const { ensureAccess } = useAttendanceAdminGate()
const toast = useToast()

const weekStart = ref(mondayOf(new Date()))
const weekEnd = computed(() => addDays(weekStart.value, 6))

const sheet = ref<MyTimesheet | null>(null)
const lists = ref<JobListItem[]>([])
const jobs = ref<Job[]>([])
const staff = ref<Unit[]>([])

const profile = reactive({
  full_name: '',
  code: '',
  audit_grade_id: null as string | null,
  default_approver_id: null as string | null,
})

const profileError = ref('')
const savingProfile = ref(false)
const loading = ref(true)
const loadError = ref('')
const notLinked = ref('')

useAutoClearAlerts(loadError)

const dialogOpen = ref(false)
const editingEntry = ref<TimesheetEntry | null>(null)
const submitting = ref(false)

const deleteTarget = ref<TimesheetEntry | null>(null)
const deleteOpen = ref(false)
const deleting = ref(false)
const deleteError = ref('')

const entries = computed(() => sheet.value?.entries ?? [])
const editable = (e: TimesheetEntry) => e.status === 'draft' || e.status === 'queried'
const pendingCount = computed(() => entries.value.filter(editable).length)

const gradeOptions = computed(() =>
  lists.value.filter(item => item.list_key === 'grade' && item.is_active).map(item => ({ title: item.label, value: item.id })),
)

const approverOptions = computed(() =>
  staff.value
    .filter(person => person.id !== sheet.value?.staff.id)
    .map(person => ({ title: `${person.full_name} (${person.code})`, value: person.id })),
)

const profileDirty = computed(() => {
  const current = sheet.value?.staff
  if (!current)
    return false

  return profile.full_name.trim() !== current.full_name
    || profile.code.trim() !== current.code
    || profile.audit_grade_id !== current.audit_grade_id
    || profile.default_approver_id !== current.default_approver_id
})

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
  await Promise.all([loadOptions(), loadSheet()])
})

async function loadOptions() {
  try {
    const [items, activeJobs, people] = await Promise.all([
      listJobListItems(),
      listAllJobs({ status: 'active' }),
      listAllUnits({ unit_type: 'staff', is_active: true }),
    ])

    lists.value = items
    jobs.value = activeJobs
    staff.value = people
  }
  catch (e) {
    loadError.value = formatApiError(e, 'Could not load lists and jobs.')
  }
}

async function loadSheet() {
  loading.value = true
  loadError.value = ''
  notLinked.value = ''
  try {
    sheet.value = await getMyTimesheet(weekStart.value, weekEnd.value)

    const header = sheet.value.staff

    Object.assign(profile, {
      full_name: header.full_name,
      code: header.code,
      audit_grade_id: header.audit_grade_id,
      default_approver_id: header.default_approver_id,
    })
    profileError.value = ''
  }
  catch (e) {
    const message = formatApiError(e, 'Failed to load your timesheet.')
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

watch(weekStart, () => loadSheet())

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
    await deleteMyEntry(deleteTarget.value.id)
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
    const submitted = await submitMyEntries(weekStart.value, weekEnd.value)

    toast.show(`${submitted.length} line${submitted.length === 1 ? '' : 's'} submitted`)
    await loadSheet()
  }
  catch (e) {
    loadError.value = formatApiError(e, 'Could not submit.')
  }
  finally {
    submitting.value = false
  }
}

async function saveProfile() {
  if (!profile.full_name.trim() || !profile.code.trim()) {
    profileError.value = 'Enter your name and staff ID.'

    return
  }
  savingProfile.value = true
  profileError.value = ''
  try {
    await updateMyProfile({
      full_name: profile.full_name.trim(),
      code: profile.code.trim(),
      audit_grade_id: profile.audit_grade_id,
      default_approver_id: profile.default_approver_id,
    })
    toast.show('Staff details saved')
    await loadSheet()
  }
  catch (e) {
    profileError.value = formatApiError(e, 'Could not save your staff details.')
  }
  finally {
    savingProfile.value = false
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
    <div class="text-h5 font-weight-medium">
      Daily Timesheet
    </div>
    <VCard
      v-if="sheet"
      variant="outlined"
      class="pa-4 mb-4"
    >
      <div class="text-subtitle-2 mb-1">
        Your details
      </div>
      <p class="text-caption text-medium-emphasis mb-3">
        Type these here, the same way as the Excel header. They stay on your staff record. Chargeable rows are still approved by the engagement manager or partner.
      </p>
      <VAlert
        v-if="profileError"
        type="error"
        variant="tonal"
        density="compact"
        class="mb-3"
      >
        {{ profileError }}
      </VAlert>
      <VRow class="dense-form-row">
        <VCol
          cols="12"
          sm="6"
          md="3"
        >
          <VTextField
            v-model="profile.full_name"
            label="Staff / Partner Name *"
            maxlength="255"
          />
        </VCol>
        <VCol
          cols="12"
          sm="6"
          md="2"
        >
          <VTextField
            v-model="profile.code"
            label="Staff / Partner ID *"
            maxlength="100"
          />
        </VCol>
        <VCol
          cols="12"
          sm="6"
          md="3"
        >
          <JobListField
            :model-value="profile.audit_grade_id"
            :items="gradeOptions"
            list-key="grade"
            label="Firm Grade"
            clearable
            @update:model-value="profile.audit_grade_id = $event"
            @created="item => lists.push(item)"
          />
        </VCol>
        <VCol
          cols="12"
          sm="6"
          md="3"
        >
          <VAutocomplete
            v-model="profile.default_approver_id"
            :items="approverOptions"
            label="Primary Approver"
            clearable
          />
        </VCol>
        <VCol
          cols="12"
          class="d-flex justify-end"
        >
          <VBtn
            color="primary"
            :loading="savingProfile"
            :disabled="!profileDirty"
            @click="saveProfile"
          >
            Save
          </VBtn>
        </VCol>
      </VRow>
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
      <VBtn
        v-if="sheet"
        color="primary"
        variant="tonal"
        prepend-icon="ri-add-line"
        @click="openCreate"
      >
        Add row
      </VBtn>
      <VBtn
        v-if="sheet"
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
                <th>Status</th>
                <th>AFRC Compliance Check</th>
                <th class="text-end" />
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="entry in entries"
                :key="entry.id"
              >
                <td>
                  {{ weekdayLabel(entry.work_date) }}
                  <div class="text-caption text-medium-emphasis">
                    {{ entry.work_date }}
                  </div>
                </td>
                <td>{{ entry.category?.label }}</td>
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
                <td class="text-end font-weight-medium">
                  {{ entry.total_hours.toFixed(1) }}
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
                    v-if="entry.status === 'queried' && entry.review_note"
                    class="text-caption text-warning"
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
                <td class="text-end text-no-wrap">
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
                  colspan="12"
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
      {{ deleteTarget?.work_date }} · {{ deleteTarget ? workLabel(deleteTarget) : '' }} · {{ deleteTarget?.total_hours }} h
    </AttendanceConfirmDialog>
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
</style>
