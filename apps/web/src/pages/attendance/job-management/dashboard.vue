<script setup lang="ts">
import { type Job, listAllJobs } from '@/api/attendance/jobs'
import { type LocationItem, listLocations } from '@/api/attendance/locations'
import { type TimesheetDashboard, getTimesheetDashboard } from '@/api/attendance/timesheets'
import { listAllUnits } from '@/api/attendance/units'
import { useAutoClearAlerts } from '@/composables/useAutoClearAlert'
import { formatApiError } from '@/utils/formatApiDetail'
import { toIsoDate } from '@/utils/shiftDisplay'

definePage({ meta: {} })

const { authStore, ensureAccess } = useAttendanceAdminGate()
const isAdmin = computed(() => authStore.isAdmin)

const today = new Date()
const dateFrom = ref(toIsoDate(new Date(today.getFullYear(), today.getMonth(), 1)))
const dateTo = ref(toIsoDate(new Date(today.getFullYear(), today.getMonth() + 1, 0)))
const filterTeam = ref('')
const filterStaff = ref('')
const filterJob = ref('')
const includeDrafts = ref(false)

const data = ref<TimesheetDashboard | null>(null)
const locations = ref<LocationItem[]>([])
const staffOptions = ref<{ title: string; value: string }[]>([])
const jobs = ref<Job[]>([])
const loading = ref(true)
const loadError = ref('')
const notLinked = ref('')

useAutoClearAlerts(loadError)

const teamOptions = computed(() => [
  { title: 'All Teams', value: '' },
  ...locations.value.map(loc => ({ title: loc.name_en || loc.name_zh || loc.code || loc.id, value: loc.id })),
])

const staffFilterOptions = computed(() => [{ title: 'All staff', value: '' }, ...staffOptions.value])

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

onMounted(async () => {
  if (!(await ensureAccess({ requireAdmin: false })))
    return
  await Promise.all([loadOptions(), loadDashboard()])
})

async function loadOptions() {
  try {
    const [allJobs, locs, staff] = await Promise.all([
      listAllJobs({}),
      isAdmin.value ? listLocations({ is_active: true, page_size: 200 }) : Promise.resolve([]),
      isAdmin.value ? listAllUnits({ unit_type: 'staff', is_active: true }) : Promise.resolve([]),
    ])

    jobs.value = allJobs
    locations.value = locs
    staffOptions.value = staff.map(s => ({ title: `${s.full_name} (${s.code})`, value: s.id }))
  }
  catch (e) {
    loadError.value = formatApiError(e, 'Could not load filters.')
  }
}

async function loadDashboard() {
  if (!dateFrom.value || !dateTo.value)
    return
  loading.value = true
  loadError.value = ''
  notLinked.value = ''
  try {
    data.value = await getTimesheetDashboard({
      date_from: dateFrom.value,
      date_to: dateTo.value,
      location_id: filterTeam.value || undefined,
      staff_unit_id: filterStaff.value || undefined,
      job_id: filterJob.value || undefined,
      include_drafts: includeDrafts.value,
    })
  }
  catch (e) {
    data.value = null

    const message = formatApiError(e, 'Failed to load the dashboard.')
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

watch([dateFrom, dateTo, filterTeam, filterStaff, filterJob, includeDrafts], () => loadDashboard())
</script>

<template>
  <VContainer>
    <div class="text-h5 font-weight-medium">
      Summary Dashboard
    </div>
    <div class="text-body-2 text-medium-emphasis mb-3">
      {{ isAdmin ? 'Staff in your teams' : 'Your own time' }}
      · {{ data?.totals.line_count ?? 0 }} lines
    </div>
    <div class="jm-toolbar mb-4">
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
        v-if="isAdmin"
        v-model="filterTeam"
        class="jm-field"
        :items="teamOptions"
        label="Team"
        density="compact"
        hide-details
      />
      <VAutocomplete
        v-if="isAdmin"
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
      <VCheckbox
        v-model="includeDrafts"
        label="Include drafts"
        density="compact"
        hide-details
      />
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

    <template v-if="data">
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

      <VCard
        class="mb-4"
        :loading="loading"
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
                  {{ row.staff.full_name }}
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
        class="mb-4"
        :loading="loading"
      >
        <VCardTitle>Engagement budget vs actual</VCardTitle>
        <VCardSubtitle>To date counts every line on the engagement, not just this period.</VCardSubtitle>
        <div class="ts-table-scroll">
          <VTable class="ts-table jm-data">
            <thead>
              <tr>
                <th>Engagement / Activity ID</th>
                <th>Company / Activity Name</th>
                <th>Entity Category (AFRC)</th>
                <th class="text-end">
                  Period Hours
                </th>
                <th class="text-end">
                  To Date
                </th>
                <th class="text-end">
                  Budgeted Hours
                </th>
                <th class="text-end">
                  Remaining
                </th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in data.by_job"
                :key="row.job.id"
              >
                <td>
                  {{ row.job.code }}
                  <div class="text-caption text-medium-emphasis">
                    {{ row.job.engagement }}
                  </div>
                </td>
                <td>{{ row.job.client?.full_name ?? '—' }}</td>
                <td>{{ row.job.entity_category === 'pie' ? 'PIE (Listed)' : 'Non-PIE' }}</td>
                <td class="text-end">
                  {{ hours(row.period_hours) }}
                </td>
                <td class="text-end">
                  {{ hours(row.to_date_hours) }}
                </td>
                <td class="text-end">
                  {{ row.budget_hours === null ? '—' : hours(row.budget_hours) }}
                </td>
                <td
                  class="text-end"
                  :class="row.remaining_hours !== null && row.remaining_hours < 0 ? 'text-error' : ''"
                >
                  {{ row.remaining_hours === null ? '—' : hours(row.remaining_hours) }}
                </td>
              </tr>
              <tr v-if="!data.by_job.length">
                <td
                  colspan="7"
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
        v-if="data.alert_lines.length"
        :loading="loading"
      >
        <VCardTitle>AFRC Alerts</VCardTitle>
        <div class="ts-table-scroll">
          <VTable class="ts-table jm-data">
            <thead>
              <tr>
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
                <td>{{ entry.staff?.full_name ?? '—' }}</td>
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
</style>
