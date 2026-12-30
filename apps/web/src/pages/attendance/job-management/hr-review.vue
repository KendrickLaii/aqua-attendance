<script setup lang="ts">
import {
  type HrDecision,
  type HrWeek,
  type HrWeekState,
  type TimesheetAccess,
  type TimesheetEntry,
  type TimesheetHistoryTarget,
  getHrWeeks,
  getTimesheetAccess,
  getTimesheetReport,
  hrReview,
} from '@/api/attendance/timesheets'
import TimesheetHistoryDialog from '@/components/attendance/jobManagement/TimesheetHistoryDialog.vue'
import { useAutoClearAlerts } from '@/composables/useAutoClearAlert'
import { useJobFilterOptions } from '@/composables/useJobFilterOptions'
import { formatApiError } from '@/utils/formatApiDetail'
import { addDays, mondayOf, parseIsoDate } from '@/utils/shiftDisplay'
import {
  apiStatus,
  approvedByLabel,
  hrReviewLabel,
  hrStatusColor,
  hrStatusLabel,
  onBehalfLabels,
  personName,
  personOption,
  timesheetStatusColor,
  timesheetStatusLabel,
  timesheetWorkLabel,
  weekdayLabel,
} from '@/utils/timesheetDisplay'

definePage({ meta: {} })

const { ensureAccess } = useAttendanceAdminGate()
const toast = useToast()

const thisWeek = mondayOf(new Date())
const lastWeek = addDays(thisWeek, -7)
const weekStart = ref(lastWeek)
const weekCount = ref(1)
const filterTeam = ref('')
const filterStaff = ref('')
const filterGrade = ref('')
const filterState = ref<HrWeekState | ''>('')

const access = ref<TimesheetAccess | null>(null)
const weeks = ref<HrWeek[]>([])
const selected = ref<string[]>([])
const openKey = ref('')
const lines = ref<TimesheetEntry[]>([])
const loading = ref(true)
const linesLoading = ref(false)
const acting = ref(false)
const loadError = ref('')
const conflict = ref('')
const historyTarget = ref<TimesheetHistoryTarget | null>(null)

const confirmOpen = ref(false)
const decision = ref<HrDecision>('verified')
const decisionIds = ref<string[]>([])
const decisionRemaining = ref(0)
const note = ref('')
const actionError = ref('')

useAutoClearAlerts(loadError)

const { gradeOptions, loadFilterOptions } = useJobFilterOptions(message => {
  loadError.value = message
})

const STATES: Record<HrWeekState, { label: string; color: string }> = {
  ready: { label: 'Ready for HR', color: 'info' },
  waiting: { label: 'Awaiting approval', color: 'secondary' },
  returned: { label: 'Returned to staff', color: 'warning' },
  missing: { label: 'Not submitted', color: 'error' },
  verified: { label: 'Verified', color: 'success' },
}

const DECISIONS: Record<HrDecision, { title: string; save: string; done: string; help: string }> = {
  verified: { title: 'Verify timesheets', save: 'Verify', done: 'verified', help: 'Only approved lines are verified.' },
  queried: { title: 'Return to staff', save: 'Send query', done: 'returned', help: 'The staff member corrects the lines and submits them for approval again.' },
  pending: { title: 'Undo verification', save: 'Undo', done: 'set back to pending', help: 'The lines return to Ready for HR.' },
}

const rangeOptions = [1, 2, 4, 8, 12].map(n => ({ title: n === 1 ? '1 week' : `${n} weeks`, value: n }))
const stateOptions = [{ title: 'All statuses', value: '' }, ...Object.entries(STATES).map(([value, s]) => ({ title: s.label, value }))]
const teamOptions = computed(() => [{ title: 'All teams', value: '' }, ...(access.value?.teams ?? []).map(t => ({ title: t.name, value: t.id }))])
const staffOptions = computed(() => [{ title: 'All staff', value: '' }, ...(access.value?.report_staff ?? []).map(personOption)])

const keyOf = (w: HrWeek) => `${w.staff.id}|${w.week_start}`
const remainingOf = (w: HrWeek) => w.waiting_count + w.returned_count + w.draft_count
const selectable = (w: HrWeek) => w.can_review && w.ready_count > 0
const plural = (n: number, word = 'line') => `${n} ${word}${n === 1 ? '' : 's'}`

const counts = computed(() => (Object.keys(STATES) as HrWeekState[]).map(state => ({
  state,
  ...STATES[state],
  count: weeks.value.filter(w => w.state === state).length,
})))

const shown = computed(() => weeks.value.filter(w => !filterState.value || w.state === filterState.value))
const selectableRows = computed(() => shown.value.filter(selectable))
const chosen = computed(() => selectableRows.value.filter(w => selected.value.includes(keyOf(w))))
const allChosen = computed(() => selectableRows.value.length > 0 && chosen.value.length === selectableRows.value.length)
const chosenLines = computed(() => chosen.value.reduce((sum, w) => sum + w.ready_count, 0))
const chosenRemaining = computed(() => chosen.value.reduce((sum, w) => sum + remainingOf(w), 0))
const openWeek = computed(() => shown.value.find(w => keyOf(w) === openKey.value) ?? null)

const isVerified = (e: TimesheetEntry) => e.hr_status?.system_key === 'verified'

function progress(w: HrWeek) {
  return [
    w.ready_count ? `${w.ready_count} ready` : '',
    w.verified_count ? `${w.verified_count} verified` : '',
    w.waiting_count ? `${w.waiting_count} awaiting approval` : '',
    w.returned_count ? `${w.returned_count} returned` : '',
    w.draft_count ? `${w.draft_count} draft` : '',
  ].filter(Boolean).join(' · ') || 'Nothing recorded'
}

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
  await loadWeeks()
})

let requestId = 0

async function loadWeeks() {
  if (!access.value?.can_hr_review) {
    loading.value = false

    return
  }
  const current = ++requestId

  loading.value = true
  loadError.value = ''
  selected.value = []
  try {
    const rows = await getHrWeeks({
      date_from: addDays(weekStart.value, -7 * (weekCount.value - 1)),
      date_to: addDays(weekStart.value, 6),
      location_id: filterTeam.value || undefined,
      staff_unit_id: filterStaff.value || undefined,
      audit_grade_id: filterGrade.value || undefined,
    })

    if (current !== requestId)
      return
    weeks.value = rows
    if (openWeek.value)
      await loadLines(openWeek.value)
    else
      openKey.value = ''
  }
  catch (e) {
    if (current === requestId) {
      weeks.value = []
      loadError.value = formatApiError(e, 'Failed to load the HR review list.')
    }
  }
  finally {
    if (current === requestId)
      loading.value = false
  }
}

async function loadLines(w: HrWeek) {
  linesLoading.value = true
  try {
    const result = await getTimesheetReport({
      scope: 'all',
      status: 'any',
      staff_unit_id: w.staff.id,
      date_from: w.week_start,
      date_to: addDays(w.week_start, 6),
      page_size: 500,
    })

    if (openKey.value === keyOf(w))
      lines.value = result.entries
  }
  catch (e) {
    loadError.value = formatApiError(e, 'Failed to load the lines.')
  }
  finally {
    linesLoading.value = false
  }
}

watch([weekStart, weekCount, filterTeam, filterStaff, filterGrade], () => {
  openKey.value = ''
  conflict.value = ''
  loadWeeks()
})
watch(filterState, () => {
  selected.value = []
})

function toggleRow(w: HrWeek) {
  lines.value = []
  if (openKey.value === keyOf(w)) {
    openKey.value = ''

    return
  }
  openKey.value = keyOf(w)
  loadLines(w)
}

function onPickDate(value: string) {
  if (value)
    weekStart.value = mondayOf(parseIsoDate(value))
}

function ask(kind: HrDecision, ids: string[], remaining = 0) {
  decision.value = kind
  decisionIds.value = ids
  decisionRemaining.value = remaining
  note.value = ''
  actionError.value = ''
  conflict.value = ''
  confirmOpen.value = true
}

async function save() {
  const trimmed = note.value.trim()
  if (decision.value === 'queried' && !trimmed) {
    actionError.value = 'Say what needs to change.'

    return
  }
  acting.value = true
  try {
    await hrReview(decisionIds.value, decision.value, trimmed || null)
    confirmOpen.value = false
    toast.show(`${plural(decisionIds.value.length)} ${DECISIONS[decision.value].done}`)
    await loadWeeks()
  }
  catch (e) {
    const message = formatApiError(e, 'Could not save the HR review.')
    if (apiStatus(e) === 409) {
      confirmOpen.value = false
      await loadWeeks()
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
</script>

<template>
  <VContainer>
    <div class="text-h5 font-weight-medium">
      HR Review
    </div>
    <div class="text-body-2 text-medium-emphasis mb-3">
      One row per staff member and week. Verify approved lines, or return them to the staff member with a reason.
    </div>

    <VAlert
      v-if="access && !access.can_hr_review"
      type="info"
      variant="tonal"
      class="mb-4"
    >
      Only HR reviewers can open this page. A superadmin can turn on HR reviewer for your account.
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

    <template v-if="access?.can_hr_review">
      <div class="jm-toolbar mb-2">
        <div class="d-flex align-center">
          <VBtn
            icon="ri-arrow-left-s-line"
            variant="text"
            aria-label="Previous week"
            @click="weekStart = addDays(weekStart, -7)"
          />
          <VTextField
            :model-value="weekStart"
            type="date"
            :label="weekCount > 1 ? 'Up to week of' : 'Week of'"
            density="compact"
            hide-details
            style="width: 170px;"
            @update:model-value="onPickDate"
          />
          <VBtn
            icon="ri-arrow-right-s-line"
            variant="text"
            aria-label="Next week"
            @click="weekStart = addDays(weekStart, 7)"
          />
        </div>
        <VSelect
          v-model="weekCount"
          class="jm-field"
          :items="rangeOptions"
          label="Period"
          density="compact"
          hide-details
        />
        <VSelect
          v-model="filterTeam"
          class="jm-field"
          :items="teamOptions"
          label="Team"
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
        <VAutocomplete
          v-model="filterStaff"
          class="jm-field jm-field-wide"
          :items="staffOptions"
          label="Staff / Partner Name"
          density="compact"
          hide-details
        />
        <VSelect
          v-model="filterState"
          class="jm-field"
          :items="stateOptions"
          label="Status"
          density="compact"
          hide-details
        />
      </div>
      <div class="d-flex flex-wrap gap-2 mb-4">
        <VChip
          v-for="option in [{ title: 'This week', value: thisWeek }, { title: 'Last week', value: lastWeek }]"
          :key="option.value"
          size="small"
          :color="weekStart === option.value ? 'primary' : undefined"
          :variant="weekStart === option.value ? 'flat' : 'tonal'"
          @click="weekStart = option.value"
        >
          {{ option.title }}
        </VChip>
      </div>

      <VRow class="mb-2">
        <VCol
          v-for="card in counts"
          :key="card.state"
          cols="6"
          sm="4"
          md
        >
          <VCard
            variant="outlined"
            :color="filterState === card.state ? card.color : undefined"
            :aria-pressed="filterState === card.state"
            @click="filterState = filterState === card.state ? '' : card.state"
          >
            <VCardText class="py-3">
              <div class="text-caption text-medium-emphasis">
                {{ card.label }}
              </div>
              <div
                class="text-h6"
                :class="`text-${card.color}`"
              >
                {{ card.count }}
              </div>
            </VCardText>
          </VCard>
        </VCol>
      </VRow>

      <div
        v-if="selectableRows.length"
        class="d-flex flex-wrap align-center gap-3 mb-3"
      >
        <VBtn
          color="success"
          prepend-icon="ri-check-double-line"
          :disabled="!chosen.length"
          @click="ask('verified', chosen.flatMap(w => w.ready_ids), chosenRemaining)"
        >
          Verify selected ({{ plural(chosenLines) }})
        </VBtn>
        <span
          v-if="chosenRemaining"
          class="text-body-2 text-warning"
        >
          {{ plural(chosenRemaining) }} in the selection will remain, because they are not approved.
        </span>
      </div>

      <VCard :loading="loading">
        <div class="ts-table-scroll">
          <VTable class="jm-data">
            <thead>
              <tr>
                <th>
                  <VCheckbox
                    :model-value="allChosen"
                    :disabled="!selectableRows.length"
                    density="compact"
                    hide-details
                    aria-label="Select all"
                    @update:model-value="value => selected = value ? selectableRows.map(keyOf) : []"
                  />
                </th>
                <th>Staff / Partner Name</th>
                <th>Team</th>
                <th>Week</th>
                <th>Status</th>
                <th class="text-end">
                  Hours
                </th>
                <th>Lines</th>
                <th />
              </tr>
            </thead>
            <tbody>
              <template
                v-for="w in shown"
                :key="keyOf(w)"
              >
                <tr>
                  <td>
                    <VCheckbox
                      v-if="selectable(w)"
                      v-model="selected"
                      :value="keyOf(w)"
                      density="compact"
                      hide-details
                      :aria-label="`Select ${personName(w.staff)}`"
                    />
                  </td>
                  <td>
                    {{ personName(w.staff) }}
                    <div class="text-caption text-medium-emphasis">
                      {{ w.staff.code }}<template v-if="!w.can_review">
                        · Your own timesheet, another HR reviewer handles it
                      </template>
                    </div>
                  </td>
                  <td>{{ w.team }}</td>
                  <td class="text-no-wrap">
                    {{ w.week_start }}
                  </td>
                  <td>
                    <VChip
                      size="small"
                      label
                      :color="STATES[w.state].color"
                    >
                      {{ STATES[w.state].label }}
                    </VChip>
                  </td>
                  <td class="text-end">
                    {{ w.total_hours.toFixed(1) }}
                  </td>
                  <td class="text-body-2">
                    {{ progress(w) }}
                  </td>
                  <td class="text-end">
                    <template v-if="w.state !== 'missing'">
                      <VBtn
                        v-if="selectable(w)"
                        size="small"
                        color="success"
                        variant="tonal"
                        @click="ask('verified', w.ready_ids, remainingOf(w))"
                      >
                        Verify week
                      </VBtn>
                      <VBtn
                        size="small"
                        variant="text"
                        :append-icon="openKey === keyOf(w) ? 'ri-arrow-up-s-line' : 'ri-arrow-down-s-line'"
                        @click="toggleRow(w)"
                      >
                        Lines
                      </VBtn>
                    </template>
                  </td>
                </tr>
                <tr v-if="openKey === keyOf(w)">
                  <td
                    colspan="8"
                    class="hr-detail"
                  >
                    <VProgressLinear
                      v-if="linesLoading"
                      indeterminate
                    />
                    <VTable
                      density="compact"
                      class="my-2"
                    >
                      <thead>
                        <tr>
                          <th>Work Date</th>
                          <th>Engagement / Activity</th>
                          <th>Work Performed</th>
                          <th class="text-end">
                            Hours
                          </th>
                          <th>Approval</th>
                          <th>HR Review</th>
                          <th />
                        </tr>
                      </thead>
                      <tbody>
                        <tr
                          v-for="line in lines"
                          :key="line.id"
                        >
                          <td class="text-no-wrap">
                            {{ weekdayLabel(line.work_date) }} {{ line.work_date }}
                          </td>
                          <td>
                            {{ timesheetWorkLabel(line) }}
                            <div class="text-caption text-medium-emphasis">
                              {{ [line.category?.label, line.role?.label, line.phase?.label].filter(Boolean).join(' · ') }}
                            </div>
                            <div
                              v-for="label in onBehalfLabels(line)"
                              :key="label"
                              class="text-caption text-medium-emphasis"
                            >
                              {{ label }}
                            </div>
                          </td>
                          <td class="wrap">
                            {{ line.description ?? '' }}
                            <div
                              v-for="alert in line.alerts"
                              :key="alert.code"
                              class="text-caption text-error"
                            >
                              {{ alert.message }}
                            </div>
                          </td>
                          <td class="text-end">
                            {{ line.total_hours.toFixed(1) }}
                            <div
                              v-if="line.ot_hours"
                              class="text-caption text-medium-emphasis"
                            >
                              incl. {{ line.ot_hours.toFixed(1) }} OT
                            </div>
                          </td>
                          <td>
                            <VChip
                              size="x-small"
                              label
                              :color="timesheetStatusColor(line.status)"
                            >
                              {{ timesheetStatusLabel(line.status) }}
                            </VChip>
                            <div class="text-caption text-medium-emphasis">
                              {{ approvedByLabel(line) }}
                            </div>
                            <div
                              v-if="line.review_note"
                              class="text-caption"
                            >
                              {{ line.review_note }}
                            </div>
                          </td>
                          <td>
                            <VChip
                              v-if="line.hr_status || line.status === 'approved'"
                              size="x-small"
                              label
                              :color="hrStatusColor(line)"
                            >
                              {{ hrStatusLabel(line) }}
                            </VChip>
                            <template v-else>
                              —
                            </template>
                            <div class="text-caption text-medium-emphasis">
                              {{ hrReviewLabel(line) }}
                            </div>
                            <div
                              v-if="line.hr_note"
                              class="text-caption"
                            >
                              {{ line.hr_note }}
                            </div>
                          </td>
                          <td class="text-end">
                            <template v-if="w.can_review && line.status === 'approved'">
                              <VBtn
                                v-if="isVerified(line)"
                                size="small"
                                variant="text"
                                @click="ask('pending', [line.id])"
                              >
                                Undo
                              </VBtn>
                              <VBtn
                                v-else
                                size="small"
                                color="success"
                                variant="text"
                                @click="ask('verified', [line.id])"
                              >
                                Verify
                              </VBtn>
                              <VBtn
                                size="small"
                                color="warning"
                                variant="text"
                                @click="ask('queried', [line.id])"
                              >
                                Query
                              </VBtn>
                            </template>
                            <VBtn
                              icon="ri-history-line"
                              size="small"
                              variant="text"
                              title="History"
                              aria-label="History"
                              @click="historyTarget = { title: `${personName(w.staff)} · ${line.work_date}`, entryId: line.id }"
                            />
                          </td>
                        </tr>
                      </tbody>
                    </VTable>
                  </td>
                </tr>
              </template>
              <tr v-if="!shown.length && !loading">
                <td
                  colspan="8"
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

    <AttendanceFormDialog
      v-model="confirmOpen"
      :title="DECISIONS[decision].title"
      :save-label="DECISIONS[decision].save"
      :saving="acting"
      :error="actionError"
      @save="save"
      @cancel="confirmOpen = false"
      @clear-error="actionError = ''"
    >
      <p class="text-body-2 mb-3">
        {{ plural(decisionIds.length) }}. {{ DECISIONS[decision].help }}
      </p>
      <VAlert
        v-if="decisionRemaining"
        type="warning"
        variant="tonal"
        density="compact"
        class="mb-3"
      >
        {{ plural(decisionRemaining) }} will remain unreviewed (awaiting approval, returned or draft).
      </VAlert>
      <VTextarea
        v-model="note"
        :label="decision === 'queried' ? 'What needs to change?' : 'Note (optional)'"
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
.jm-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
}

.jm-field {
  flex: 1 1 150px;
  max-width: 220px;
  min-width: 140px;
}

.jm-field-wide {
  flex-basis: 220px;
  max-width: 280px;
}

.ts-table-scroll {
  overflow-x: auto;
}

.hr-detail {
  background: rgba(var(--v-theme-on-surface), 0.03);
}
</style>
