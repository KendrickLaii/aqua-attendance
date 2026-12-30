<script setup lang="ts">
import { type Job, listAllJobs } from '@/api/attendance/jobs'
import { type TimesheetAccess, type TimesheetDashboard, getTimesheetAccess, getTimesheetDashboard } from '@/api/attendance/timesheets'
import DateRangePresets from '@/components/attendance/jobManagement/DateRangePresets.vue'
import { useAutoClearAlerts } from '@/composables/useAutoClearAlert'
import { useJobFilterOptions } from '@/composables/useJobFilterOptions'
import { formatApiError } from '@/utils/formatApiDetail'
import { printTimesheetDashboard, readPrintSections } from '@/utils/printTimesheetDashboard'
import { toIsoDate } from '@/utils/shiftDisplay'
import { dateTimeLabel, personName, personOption, timesheetStatusColor, timesheetStatusLabel } from '@/utils/timesheetDisplay'

definePage({ meta: {} })

const { ensureAccess } = useAttendanceAdminGate()
const access = ref<TimesheetAccess | null>(null)
const canViewTeam = computed(() => !!access.value?.can_view_team)
const sectionsRef = ref<HTMLElement | null>(null)

const CPD_TARGET_HOURS = 20

const today = new Date()
const dateFrom = ref(toIsoDate(new Date(today.getFullYear(), today.getMonth(), 1)))
const dateTo = ref(toIsoDate(new Date(today.getFullYear(), today.getMonth() + 1, 0)))
const filterTeam = ref('')
const filterStaff = ref('')
const filterJob = ref('')
const filterRole = ref('')
const filterGrade = ref('')
const includeDrafts = ref(false)

const data = ref<TimesheetDashboard | null>(null)
const jobs = ref<Job[]>([])
const loading = ref(true)
const loadError = ref('')
const notLinked = ref('')

useAutoClearAlerts(loadError)

const { roleOptions, gradeOptions, loadFilterOptions } = useJobFilterOptions(message => {
  loadError.value = message
})

const teamOptions = computed(() => [
  { title: 'All Teams', value: '' },
  ...(access.value?.teams ?? []).map(team => ({ title: team.name, value: team.id })),
])

const staffFilterOptions = computed(() => [{ title: 'All staff', value: '' }, ...(access.value?.report_staff ?? []).map(personOption)])

const scopeText = computed(() => {
  if (!canViewTeam.value)
    return 'Your own time'
  if (access.value?.sees_assigned_only)
    return 'Your own time and lines assigned to you'
  if (access.value?.can_hr_review)
    return 'Staff across the firm'

  return 'Staff in your team'
})

const jobOptions = computed(() => [
  { title: 'All jobs', value: '' },
  ...jobs.value.map(job => ({ title: `${job.code} · ${job.client?.full_name ?? ''}`, value: job.id })),
])

function hours(value: number) {
  return value.toFixed(1)
}

function percent(value: number | null) {
  return value === null ? '—' : `${Math.round(value * 100)}%`
}

const cards = computed(() => {
  const t = data.value?.totals
  if (!t)
    return []

  return [
    { label: 'Total Logged Hours', value: hours(t.total_hours) },
    { label: 'Chargeable Audit Hrs', value: hours(t.chargeable_hours) },
    { label: 'PIE Engagement Hrs', value: hours(t.pie_hours) },
    { label: 'Overtime (OT) Hrs', value: hours(t.ot_hours) },
    { label: 'Chargeable Util. %', value: percent(t.utilisation) },
    { label: 'AFRC Alerts', value: String(t.alert_count), color: t.alert_count ? 'error' : undefined },
  ]
})

const categoryTotal = computed(() => {
  const rows = data.value?.by_category ?? []

  return {
    normal: rows.reduce((sum, r) => sum + r.normal_hours, 0),
    ot: rows.reduce((sum, r) => sum + r.ot_hours, 0),
    total: rows.reduce((sum, r) => sum + r.total_hours, 0),
    count: rows.reduce((sum, r) => sum + r.entry_count, 0),
  }
})

const reconciliation = computed(() => {
  const r = data.value?.reconciliation
  if (!r)
    return []

  return [
    { label: 'Total Overtime (OT) Hours Worked & Logged', hours: r.ot_hours, note: r.ot_hours > 0 ? 'OT Earned & Auditable' : 'No OT Logged' },
    { label: 'Less: Overtime Compensation Leave (OTL) Taken', hours: r.otl_hours, note: 'Code: LV-OTL' },
    {
      label: 'Net Overtime Balance (OT Worked minus OTL Taken)',
      hours: r.net_ot_hours,
      note: r.net_ot_hours < 0 ? 'ALERT: OTL Exceeds Logged OT' : 'Reconciled',
      alert: r.net_ot_hours < 0,
    },
    {
      label: `CPD & Technical Audit Training Hours (Target >= ${CPD_TARGET_HOURS}h/yr)`,
      hours: r.cpd_hours,
      note: r.cpd_hours >= CPD_TARGET_HOURS ? `Meets ${CPD_TARGET_HOURS}h Annual Target` : `In Progress (<${CPD_TARGET_HOURS}h)`,
    },
    { label: 'Annual Leave (AL) Hours Taken', hours: r.annual_leave_hours, note: 'Code: LV-AL' },
    { label: 'Study & Exam Leave Hours Taken (HKICPA / QP)', hours: r.study_exam_hours, note: 'Codes: LV-STUDY / LV-EXAM' },
    { label: 'Sick Leave (SL) & Other Leave Hours Taken', hours: r.sick_other_hours, note: 'Codes: LV-SL / BL / NPL' },
  ]
})

function splitTotal(rows: { pie_hours: number; non_pie_hours: number; total_hours: number }[]) {
  return {
    pie: rows.reduce((sum, r) => sum + r.pie_hours, 0),
    nonPie: rows.reduce((sum, r) => sum + r.non_pie_hours, 0),
    total: rows.reduce((sum, r) => sum + r.total_hours, 0),
  }
}

const phaseTotal = computed(() => splitTotal(data.value?.by_phase ?? []))
const roleTotal = computed(() => splitTotal(data.value?.by_role ?? []))

onMounted(async () => {
  if (!(await ensureAccess({ requireAdmin: false })))
    return
  await Promise.all([loadOptions(), loadFilterOptions(), loadDashboard()])
})

async function loadOptions() {
  try {
    const [allJobs, granted] = await Promise.all([listAllJobs({}), getTimesheetAccess()])

    jobs.value = allJobs
    access.value = granted
  }
  catch (e) {
    loadError.value = formatApiError(e, 'Could not load filters.')
  }
}

let requestId = 0

async function loadDashboard() {
  if (!dateFrom.value || !dateTo.value)
    return
  const current = ++requestId

  loading.value = true
  loadError.value = ''
  notLinked.value = ''
  try {
    const result = await getTimesheetDashboard({
      date_from: dateFrom.value,
      date_to: dateTo.value,
      location_id: filterTeam.value || undefined,
      staff_unit_id: filterStaff.value || undefined,
      job_id: filterJob.value || undefined,
      role_id: filterRole.value || undefined,
      audit_grade_id: filterGrade.value || undefined,
      include_drafts: includeDrafts.value,
    })

    if (current === requestId)
      data.value = result
  }
  catch (e) {
    if (current !== requestId)
      return
    data.value = null

    const message = formatApiError(e, 'Failed to load the dashboard.')
    const status = e && typeof e === 'object' && 'statusCode' in e ? (e as { statusCode?: number }).statusCode : undefined
    if (status === 409)
      notLinked.value = message
    else
      loadError.value = message
  }
  finally {
    if (current === requestId)
      loading.value = false
  }
}

function printSummary() {
  if (!data.value || !sectionsRef.value)
    return
  const titleOf = (options: { title: string; value: string }[], value: string) => options.find(o => o.value === value)?.title ?? ''
  const own = access.value?.staff.find(person => person.id === access.value?.own_staff_id)

  const scope = [
    filterTeam.value ? `Team: ${titleOf(teamOptions.value, filterTeam.value)}` : '',
    filterStaff.value
      ? `Staff: ${titleOf(staffFilterOptions.value, filterStaff.value)}`
      : !canViewTeam.value && own ? `Staff: ${personOption(own).title}` : `Scope: ${scopeText.value}`,
    filterJob.value ? `Job: ${titleOf(jobOptions.value, filterJob.value)}` : '',
    filterRole.value ? `Role: ${titleOf(roleOptions.value, filterRole.value)}` : '',
    filterGrade.value ? `Firm Grade: ${titleOf(gradeOptions.value, filterGrade.value)}` : '',
    includeDrafts.value ? 'Includes drafts' : 'Submitted lines only',
  ].filter(Boolean)

  try {
    printTimesheetDashboard({
      firmName: access.value?.firm_name ?? '',
      period: `${data.value.date_from} to ${data.value.date_to}`,
      scope,
      cards: cards.value,
      sections: readPrintSections(sectionsRef.value),
      printedAt: dateTimeLabel(new Date().toISOString()),
    })
  }
  catch (e) {
    loadError.value = e instanceof Error ? e.message : 'Could not print the summary.'
  }
}

watch([dateFrom, dateTo, filterTeam, filterStaff, filterJob, filterRole, filterGrade, includeDrafts], () => loadDashboard())
</script>

<template>
  <VContainer>
    <div class="text-h5 font-weight-medium">
      Summary Dashboard
    </div>
    <div class="text-body-2 text-medium-emphasis mb-3">
      {{ scopeText }}
      · {{ data?.totals.line_count ?? 0 }} lines · laid out like the Excel AFRC Summary Dashboard
    </div>
    <div class="jm-toolbar mb-2">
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
      <VSelect
        v-if="access?.teams.length"
        v-model="filterTeam"
        class="jm-field"
        :items="teamOptions"
        label="Team"
        density="compact"
        hide-details
      />
      <VAutocomplete
        v-if="canViewTeam"
        v-model="filterStaff"
        class="jm-field jm-field-wide"
        :items="staffFilterOptions"
        label="Staff"
        density="compact"
        hide-details
      />
      <VAutocomplete
        v-model="filterJob"
        class="jm-field jm-field-wide"
        :items="jobOptions"
        label="Job"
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
        v-if="canViewTeam"
        v-model="filterGrade"
        class="jm-field"
        :items="gradeOptions"
        label="Firm Grade"
        density="compact"
        hide-details
      />
      <VCheckbox
        v-model="includeDrafts"
        label="Include drafts"
        density="compact"
        hide-details
      />
      <VBtn
        variant="tonal"
        prepend-icon="ri-printer-line"
        :disabled="!data || !access || loading"
        @click="printSummary"
      >
        Print / PDF
      </VBtn>
    </div>
    <DateRangePresets
      v-model:from="dateFrom"
      v-model:to="dateTo"
      class="mb-4"
    />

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
      v-if="data"
      ref="sectionsRef"
    >
      <VRow class="mb-2">
        <VCol
          v-for="card in cards"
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

      <VRow>
        <VCol
          cols="12"
          lg="7"
        >
          <VCard
            class="h-100"
            :loading="loading"
            data-print-section
          >
            <VCardTitle>A. Time Category &amp; Utilization Summary</VCardTitle>
            <VCardSubtitle>HKSQM 1 resource monitoring</VCardSubtitle>
            <div class="ts-table-scroll">
              <VTable class="ts-table jm-data">
                <thead>
                  <tr>
                    <th>Time Category</th>
                    <th class="text-end">
                      Normal Hours
                    </th>
                    <th class="text-end">
                      Overtime (OT) Hrs
                    </th>
                    <th class="text-end">
                      Total Actual Hrs
                    </th>
                    <th class="text-end">
                      % of Total Hrs
                    </th>
                    <th class="text-end">
                      Entry Count
                    </th>
                  </tr>
                </thead>
                <tbody>
                  <tr
                    v-for="row in data.by_category"
                    :key="row.label"
                  >
                    <td>{{ row.label }}</td>
                    <td class="text-end">
                      {{ hours(row.normal_hours) }}
                    </td>
                    <td class="text-end">
                      {{ hours(row.ot_hours) }}
                    </td>
                    <td class="text-end">
                      {{ hours(row.total_hours) }}
                    </td>
                    <td class="text-end">
                      {{ percent(row.share) }}
                    </td>
                    <td class="text-end">
                      {{ row.entry_count }}
                    </td>
                  </tr>
                  <tr class="font-weight-bold">
                    <td>TOTAL ALL CATEGORIES</td>
                    <td class="text-end">
                      {{ hours(categoryTotal.normal) }}
                    </td>
                    <td class="text-end">
                      {{ hours(categoryTotal.ot) }}
                    </td>
                    <td class="text-end">
                      {{ hours(categoryTotal.total) }}
                    </td>
                    <td class="text-end">
                      {{ categoryTotal.total ? '100%' : '—' }}
                    </td>
                    <td class="text-end">
                      {{ categoryTotal.count }}
                    </td>
                  </tr>
                </tbody>
              </VTable>
            </div>
          </VCard>
        </VCol>
        <VCol
          cols="12"
          lg="5"
        >
          <VCard
            class="h-100"
            :loading="loading"
            data-print-section
          >
            <VCardTitle>B. OTL &amp; HKICPA CPD Reconciliation</VCardTitle>
            <VCardSubtitle>HR &amp; HKSQM 1 compliance metrics</VCardSubtitle>
            <div class="ts-table-scroll">
              <VTable class="ts-table jm-data">
                <thead>
                  <tr>
                    <th>Compliance Metric</th>
                    <th class="text-end">
                      Hours
                    </th>
                    <th>Status / Note</th>
                  </tr>
                </thead>
                <tbody>
                  <tr
                    v-for="row in reconciliation"
                    :key="row.label"
                  >
                    <td class="ts-wrap">
                      {{ row.label }}
                    </td>
                    <td class="text-end">
                      {{ hours(row.hours) }}
                    </td>
                    <td :class="row.alert ? 'text-error font-weight-medium' : 'text-medium-emphasis'">
                      {{ row.note }}
                    </td>
                  </tr>
                </tbody>
              </VTable>
            </div>
          </VCard>
        </VCol>

        <VCol
          cols="12"
          lg="6"
        >
          <VCard
            class="h-100"
            :loading="loading"
            data-print-section
          >
            <VCardTitle>C. AFRC Annex D Audit Phase Breakdown</VCardTitle>
            <VCardSubtitle>PIE vs. Non-PIE, chargeable engagement hours</VCardSubtitle>
            <div class="ts-table-scroll">
              <VTable class="ts-table jm-data">
                <thead>
                  <tr>
                    <th>Audit Phase (AFRC Standard)</th>
                    <th class="text-end">
                      PIE (Listed) Hrs
                    </th>
                    <th class="text-end">
                      Non-PIE Hrs
                    </th>
                    <th class="text-end">
                      Total Phase Hrs
                    </th>
                    <th class="text-end">
                      % Chargeable
                    </th>
                    <th>AFRC Benchmark Check</th>
                  </tr>
                </thead>
                <tbody>
                  <tr
                    v-for="row in data.by_phase"
                    :key="row.label"
                  >
                    <td class="ts-wrap">
                      {{ row.label }}
                    </td>
                    <td class="text-end">
                      {{ hours(row.pie_hours) }}
                    </td>
                    <td class="text-end">
                      {{ hours(row.non_pie_hours) }}
                    </td>
                    <td class="text-end">
                      {{ hours(row.total_hours) }}
                    </td>
                    <td class="text-end">
                      {{ percent(row.share) }}
                    </td>
                    <td class="text-medium-emphasis">
                      {{ row.total_hours > 0 ? 'Recorded' : '-' }}
                    </td>
                  </tr>
                  <tr class="font-weight-bold">
                    <td>TOTAL CHARGEABLE AUDIT PHASES</td>
                    <td class="text-end">
                      {{ hours(phaseTotal.pie) }}
                    </td>
                    <td class="text-end">
                      {{ hours(phaseTotal.nonPie) }}
                    </td>
                    <td class="text-end">
                      {{ hours(phaseTotal.total) }}
                    </td>
                    <td class="text-end">
                      {{ phaseTotal.total ? '100%' : '—' }}
                    </td>
                    <td>Annex D Ready</td>
                  </tr>
                </tbody>
              </VTable>
            </div>
          </VCard>
        </VCol>
        <VCol
          cols="12"
          lg="6"
        >
          <VCard
            class="h-100"
            :loading="loading"
            data-print-section
          >
            <VCardTitle>D. Engagement Role &amp; Supervision Ratio</VCardTitle>
            <VCardSubtitle>HKSA 220 audit quality indicator</VCardSubtitle>
            <div class="ts-table-scroll">
              <VTable class="ts-table jm-data">
                <thead>
                  <tr>
                    <th>Role on Engagement</th>
                    <th class="text-end">
                      PIE Hrs
                    </th>
                    <th class="text-end">
                      Non-PIE Hrs
                    </th>
                    <th class="text-end">
                      Total Hrs
                    </th>
                    <th class="text-end">
                      % Share
                    </th>
                  </tr>
                </thead>
                <tbody>
                  <tr
                    v-for="row in data.by_role"
                    :key="row.label"
                  >
                    <td class="ts-wrap">
                      {{ row.label }}
                    </td>
                    <td class="text-end">
                      {{ hours(row.pie_hours) }}
                    </td>
                    <td class="text-end">
                      {{ hours(row.non_pie_hours) }}
                    </td>
                    <td class="text-end">
                      {{ hours(row.total_hours) }}
                    </td>
                    <td class="text-end">
                      {{ percent(row.share) }}
                    </td>
                  </tr>
                  <tr class="font-weight-bold">
                    <td>TOTAL BY ROLE</td>
                    <td class="text-end">
                      {{ hours(roleTotal.pie) }}
                    </td>
                    <td class="text-end">
                      {{ hours(roleTotal.nonPie) }}
                    </td>
                    <td class="text-end">
                      {{ hours(roleTotal.total) }}
                    </td>
                    <td class="text-end">
                      {{ roleTotal.total ? '100%' : '—' }}
                    </td>
                  </tr>
                  <tr class="font-weight-bold">
                    <td colspan="4">
                      Leadership Supervision &amp; Review Ratio (EP + EQR + Manager / Total)
                    </td>
                    <td class="text-end">
                      {{ percent(data.leadership_ratio) }}
                    </td>
                  </tr>
                </tbody>
              </VTable>
            </div>
          </VCard>
        </VCol>
      </VRow>

      <VCard
        class="my-4"
        :loading="loading"
        data-print-section
      >
        <VCardTitle>E. Engagement Budget vs. Actual &amp; AFRC Phase Summary</VCardTitle>
        <VCardSubtitle>Logged hours are for this period. Budget Used % counts every line on the engagement to date.</VCardSubtitle>
        <div class="ts-table-scroll">
          <VTable class="ts-table jm-data">
            <thead>
              <tr>
                <th>Company Name &amp; Period</th>
                <th>Engagement ID</th>
                <th>Client Code</th>
                <th>Entity Category</th>
                <th class="text-end">
                  Firm Budget Hrs
                </th>
                <th class="text-end">
                  Logged Total Hrs
                </th>
                <th class="text-end">
                  Logged OT Hrs
                </th>
                <th class="text-end">
                  To Date
                </th>
                <th class="text-end">
                  Budget Used %
                </th>
                <th class="text-end">
                  Ph 1-2 Plan
                </th>
                <th class="text-end">
                  Ph 3 Fieldwork
                </th>
                <th class="text-end">
                  Ph 4 Complete
                </th>
                <th class="text-end">
                  Ph 5 EQR
                </th>
                <th class="text-end">
                  Ph 6 Archive
                </th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in data.by_job"
                :key="row.job.id"
              >
                <td class="ts-wrap">
                  {{ row.job.client?.full_name ?? '—' }} ({{ row.job.engagement }})
                </td>
                <td class="font-weight-medium">
                  {{ row.job.code }}
                </td>
                <td>{{ row.job.client?.code ?? '—' }}</td>
                <td>{{ row.job.entity_category === 'pie' ? 'PIE (Listed)' : 'Non-PIE' }}</td>
                <td class="text-end">
                  {{ row.budget_hours === null ? '—' : hours(row.budget_hours) }}
                </td>
                <td class="text-end">
                  {{ hours(row.period_hours) }}
                </td>
                <td class="text-end">
                  {{ hours(row.period_ot_hours) }}
                </td>
                <td class="text-end">
                  {{ hours(row.to_date_hours) }}
                </td>
                <td
                  class="text-end"
                  :class="row.budget_used !== null && row.budget_used > 1 ? 'text-error' : ''"
                >
                  {{ percent(row.budget_used) }}
                </td>
                <td class="text-end">
                  {{ hours(row.phase_1_2_hours) }}
                </td>
                <td class="text-end">
                  {{ hours(row.phase_3_hours) }}
                </td>
                <td class="text-end">
                  {{ hours(row.phase_4_hours) }}
                </td>
                <td class="text-end">
                  {{ hours(row.phase_5_hours) }}
                </td>
                <td class="text-end">
                  {{ hours(row.phase_6_hours) }}
                </td>
              </tr>
              <tr v-if="!data.by_job.length">
                <td
                  colspan="14"
                  class="text-center text-medium-emphasis py-6"
                >
                  No chargeable time in this period.
                </td>
              </tr>
            </tbody>
          </VTable>
        </div>
      </VCard>

      <VCard
        class="mb-4"
        :loading="loading"
        data-print-section
      >
        <VCardTitle>By Staff / Partner</VCardTitle>
        <VCardSubtitle>Net Overtime Balance = Overtime (OT) Hours minus OTL taken. CPD Hours = CPD &amp; Technical Audit Training.</VCardSubtitle>
        <div class="ts-table-scroll">
          <VTable class="ts-table jm-data">
            <thead>
              <tr>
                <th>Staff / Partner Name</th>
                <th class="text-end">
                  Total Actual Hours
                </th>
                <th class="text-end">
                  Chargeable Audit Hrs
                </th>
                <th class="text-end">
                  Chargeable Util. %
                </th>
                <th class="text-end">
                  Overtime (OT) Hrs
                </th>
                <th class="text-end">
                  OTL Taken
                </th>
                <th class="text-end">
                  Net Overtime Balance
                </th>
                <th class="text-end">
                  CPD Hours
                </th>
                <th class="text-end">
                  AFRC Alerts
                </th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in data.by_staff"
                :key="row.staff.id"
              >
                <td>
                  {{ personName(row.staff) }}
                  <span class="text-caption text-medium-emphasis">({{ row.staff.code }})</span>
                </td>
                <td class="text-end">
                  {{ hours(row.total_hours) }}
                </td>
                <td class="text-end">
                  {{ hours(row.chargeable_hours) }}
                </td>
                <td class="text-end">
                  {{ percent(row.utilisation) }}
                </td>
                <td class="text-end">
                  {{ hours(row.ot_hours) }}
                </td>
                <td class="text-end">
                  {{ hours(row.otl_taken_hours) }}
                </td>
                <td
                  class="text-end"
                  :class="row.otl_balance_hours < 0 ? 'text-error' : ''"
                >
                  {{ hours(row.otl_balance_hours) }}
                </td>
                <td class="text-end">
                  {{ hours(row.training_hours) }}
                </td>
                <td
                  class="text-end"
                  :class="row.alert_count ? 'text-error' : ''"
                >
                  {{ row.alert_count }}
                </td>
              </tr>
              <tr v-if="!data.by_staff.length">
                <td
                  colspan="9"
                  class="text-center text-medium-emphasis py-6"
                >
                  No time recorded in this period.
                </td>
              </tr>
            </tbody>
          </VTable>
        </div>
      </VCard>

      <VCard
        v-if="data.alert_lines.length"
        :loading="loading"
        data-print-section
      >
        <VCardTitle>AFRC Alerts</VCardTitle>
        <div class="ts-table-scroll">
          <VTable class="ts-table jm-data">
            <thead>
              <tr>
                <th class="col-status">
                  Status
                </th>
                <th>Staff / Partner Name</th>
                <th>Work Date</th>
                <th>Engagement / Activity ID</th>
                <th class="text-end">
                  Total Actual Hours
                </th>
                <th>AFRC Compliance Check</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="entry in data.alert_lines"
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
                </td>
                <td>{{ personName(entry.staff) }}</td>
                <td>{{ entry.work_date }}</td>
                <td>{{ entry.job?.code ?? entry.activity?.code ?? '—' }}</td>
                <td class="text-end">
                  {{ hours(entry.total_hours) }}
                </td>
                <td>
                  <div
                    v-for="alert in entry.alerts"
                    :key="alert.code"
                    class="text-caption text-error"
                  >
                    {{ alert.message }}
                  </div>
                </td>
              </tr>
            </tbody>
          </VTable>
        </div>
      </VCard>
    </div>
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
  max-width: 200px;
  min-width: 140px;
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

.ts-table :deep(td.ts-wrap) {
  white-space: normal;
  min-width: 200px;
}
</style>
