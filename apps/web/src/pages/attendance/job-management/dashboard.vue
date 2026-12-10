<script setup lang="ts">
import { type Job, listAllJobs } from '@/api/attendance/jobs'
import { type LocationItem, listLocations } from '@/api/attendance/locations'
import { type TimesheetDashboard, getTimesheetDashboard } from '@/api/attendance/timesheets'
import { listAllUnits } from '@/api/attendance/units'
import { useAutoClearAlerts } from '@/composables/useAutoClearAlert'
import { formatApiError } from '@/utils/formatApiDetail'
import { toIsoDate } from '@/utils/timesheetDisplay'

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
    { label: 'Total hours', value: hours(t.total_hours) },
    { label: 'Chargeable', value: hours(t.chargeable_hours) },
    { label: 'PIE hours', value: hours(t.pie_hours) },
    { label: 'OT hours', value: hours(t.ot_hours) },
    { label: 'Utilisation', value: percent(t.utilisation) },
    { label: 'Alerts', value: String(t.alert_count), color: t.alert_count ? 'error' : undefined },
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
    <VRow
      class="mb-2"
      align="center"
    >
      <VCol
        cols="12"
        md="3"
      >
        <div class="text-h5 font-weight-medium">
          Dashboard
        </div>
        <div class="text-body-2 text-medium-emphasis">
          {{ isAdmin ? 'Staff in your teams' : 'Your own time' }}
          · {{ data?.totals.line_count ?? 0 }} lines
        </div>
      </VCol>
      <VCol
        cols="12"
        md="9"
        class="d-flex flex-wrap justify-md-end align-center gap-2"
      >
        <VTextField
          v-model="dateFrom"
          type="date"
          label="From"
          density="compact"
          hide-details
          style="max-width: 160px;"
        />
        <VTextField
          v-model="dateTo"
          type="date"
          label="To"
          density="compact"
          hide-details
          style="max-width: 160px;"
        />
        <VSelect
          v-if="isAdmin"
          v-model="filterTeam"
          :items="teamOptions"
          label="Team"
          density="compact"
          hide-details
          style="max-width: 180px;"
        />
        <VAutocomplete
          v-if="isAdmin"
          v-model="filterStaff"
          :items="staffFilterOptions"
          label="Staff"
          density="compact"
          hide-details
          style="max-width: 220px;"
        />
        <VAutocomplete
          v-model="filterJob"
          :items="jobOptions"
          label="Job"
          density="compact"
          hide-details
          style="max-width: 240px;"
        />
        <VCheckbox
          v-model="includeDrafts"
          label="Include drafts"
          density="compact"
          hide-details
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
        <VCardTitle>By staff</VCardTitle>
        <VCardSubtitle>OTL balance = OT earned minus OTL taken in this period. Training = CPD hours.</VCardSubtitle>
        <div class="ts-table-scroll">
          <VTable class="ts-table">
            <thead>
              <tr>
                <th>Staff</th>
                <th class="text-end">
                  Total
                </th>
                <th class="text-end">
                  Chargeable
                </th>
                <th class="text-end">
                  Utilisation
                </th>
                <th class="text-end">
                  OT
                </th>
                <th class="text-end">
                  OTL taken
                </th>
                <th class="text-end">
                  OTL balance
                </th>
                <th class="text-end">
                  Training
                </th>
                <th class="text-end">
                  Alerts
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
        <VCardTitle>Budget vs actual</VCardTitle>
        <VCardSubtitle>To date counts every line on the job, not just this period.</VCardSubtitle>
        <div class="ts-table-scroll">
          <VTable class="ts-table">
            <thead>
              <tr>
                <th>Job</th>
                <th>Client</th>
                <th>Category</th>
                <th class="text-end">
                  This period
                </th>
                <th class="text-end">
                  To date
                </th>
                <th class="text-end">
                  Budget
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
                <td>{{ row.job.entity_category === 'pie' ? 'PIE' : 'Non-PIE' }}</td>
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
        <VCardTitle>Lines with alerts</VCardTitle>
        <div class="ts-table-scroll">
          <VTable class="ts-table">
            <thead>
              <tr>
                <th>Staff</th>
                <th>Date</th>
                <th>Job / activity</th>
                <th class="text-end">
                  Hours
                </th>
                <th>Checks</th>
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
.ts-table-scroll {
  overflow-x: auto;
}

.ts-table :deep(thead th),
.ts-table :deep(tbody td) {
  white-space: nowrap;
}
</style>
