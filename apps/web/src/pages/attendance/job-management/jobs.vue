<script setup lang="ts">
import { type Job, type JobStatus, deleteJob, listJobsWithTotal } from '@/api/attendance/jobs'
import { type LocationItem, listLocations } from '@/api/attendance/locations'
import { listAllUnits } from '@/api/attendance/units'
import JobFormDialog from '@/components/attendance/jobManagement/JobFormDialog.vue'
import { useAutoClearAlerts } from '@/composables/useAutoClearAlert'
import { formatApiError } from '@/utils/formatApiDetail'

definePage({ meta: {} })

const pageSize = ref(40)
const pageSizeOptions = [10, 20, 40, 60, 100]
const SEARCH_DEBOUNCE_MS = 300

const { authStore, ensureAccess } = useAttendanceAdminGate()
const canEdit = computed(() => authStore.isAdmin)

const jobs = ref<Job[]>([])
const totalCount = ref(0)
const page = ref(1)
const loading = ref(true)
const refreshing = ref(false)
const loadError = ref('')

useAutoClearAlerts(loadError)

const locations = ref<LocationItem[]>([])
const clientOptions = ref<{ title: string; value: string }[]>([])
const staffOptions = ref<{ title: string; value: string }[]>([])

const searchQuery = ref('')
const filterTeam = ref('')
const filterStatus = ref<JobStatus | ''>('active')

const dialogOpen = ref(false)
const editingJob = ref<Job | null>(null)

const deleteConfirmOpen = ref(false)
const deleteTarget = ref<Job | null>(null)
const deleting = ref(false)
const deleteError = ref('')

const teamOptions = computed(() =>
  locations.value.map(loc => ({ title: loc.name_en || loc.name_zh || loc.code || loc.id, value: loc.id })),
)

const teamFilterOptions = computed(() => [{ title: 'All Teams', value: '' }, ...teamOptions.value])

const statusFilterOptions = [
  { title: 'All statuses', value: '' },
  { title: 'Active only', value: 'active' },
  { title: 'Closed only', value: 'closed' },
]

const totalPages = computed(() => Math.max(1, Math.ceil(totalCount.value / pageSize.value)))

const pageSubtitle = computed(() => {
  if (loading.value && !refreshing.value)
    return 'Loading…'
  let label = `${totalCount.value} job${totalCount.value === 1 ? '' : 's'}`
  if (totalPages.value > 1)
    label += ` · page ${page.value} of ${totalPages.value}`

  return label
})

const hasFilters = computed(() => !!searchQuery.value || !!filterTeam.value || filterStatus.value !== 'active')

onMounted(async () => {
  if (!(await ensureAccess({ requireAdmin: false })))
    return
  await Promise.all([loadOptions(), loadJobs()])
})

async function loadOptions() {
  try {
    const [locs, clients, staff] = await Promise.all([
      listLocations({ is_active: true, page_size: 200 }),
      listAllUnits({ unit_type: 'student', is_active: true }),
      listAllUnits({ unit_type: 'staff', is_active: true }),
    ])

    locations.value = locs
    clientOptions.value = clients.map(c => ({ title: `${c.full_name} (${c.code})`, value: c.id }))
    staffOptions.value = staff.map(s => ({ title: `${s.full_name} (${s.code})`, value: s.id }))
  }
  catch (e) {
    loadError.value = formatApiError(e, 'Could not load teams, clients and staff.')
  }
}

async function loadJobs(isRefresh = false, resetPage = false) {
  if (resetPage)
    page.value = 1
  if (isRefresh)
    refreshing.value = true
  else
    loading.value = true
  loadError.value = ''
  try {
    const result = await listJobsWithTotal({
      search: searchQuery.value || undefined,
      location_id: filterTeam.value || undefined,
      status: filterStatus.value || undefined,
      page: page.value,
      page_size: pageSize.value,
    })

    jobs.value = result.items
    totalCount.value = result.total
  }
  catch (e) {
    loadError.value = formatApiError(e, 'Failed to load jobs. Please try again.')
  }
  finally {
    loading.value = false
    refreshing.value = false
  }
}

const debouncedLoadJobs = useDebounceFn(() => loadJobs(true, true), SEARCH_DEBOUNCE_MS)

watch(searchQuery, () => debouncedLoadJobs())
watch([filterTeam, filterStatus], () => loadJobs(true, true))

function onPageSizeChange() {
  page.value = 1
  loadJobs(true)
}

function openCreate() {
  editingJob.value = null
  dialogOpen.value = true
}

function openEdit(job: Job) {
  editingJob.value = job
  dialogOpen.value = true
}

function openDeleteConfirm(job: Job) {
  deleteError.value = ''
  deleteTarget.value = job
  deleteConfirmOpen.value = true
}

async function confirmDelete() {
  if (!deleteTarget.value)
    return
  deleting.value = true
  deleteError.value = ''
  try {
    await deleteJob(deleteTarget.value.id)
    deleteConfirmOpen.value = false
    deleteTarget.value = null
    await loadJobs(true)
  }
  catch (e) {
    deleteError.value = formatApiError(e, 'Could not delete job')
  }
  finally {
    deleting.value = false
  }
}

function teamLabel(job: Job) {
  return job.location?.name_en || job.location?.name_zh || '—'
}

function deadlineClass(job: Job) {
  if (!job.archive_deadline || job.status === 'closed')
    return ''

  return job.archive_deadline < new Date().toLocaleDateString('en-CA') ? 'text-error font-weight-medium' : ''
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
        sm="8"
      >
        <div class="text-h5 font-weight-medium">
          Jobs
        </div>
        <div class="text-body-2 text-medium-emphasis">
          {{ pageSubtitle }}
        </div>
      </VCol>
      <VCol
        cols="12"
        sm="4"
        class="d-flex flex-wrap justify-sm-end gap-2"
      >
        <VBtn
          variant="tonal"
          color="primary"
          prepend-icon="ri-refresh-line"
          :loading="refreshing"
          @click="loadJobs(true)"
        >
          Refresh
        </VBtn>
        <VBtn
          v-if="canEdit"
          color="primary"
          prepend-icon="ri-add-line"
          @click="openCreate"
        >
          Add Job
        </VBtn>
      </VCol>
    </VRow>

    <VRow
      class="mb-4"
      align="center"
    >
      <VCol
        cols="12"
        sm="4"
        md="3"
      >
        <VTextField
          v-model="searchQuery"
          placeholder="Search job, engagement or client..."
          prepend-inner-icon="ri-search-line"
          density="compact"
          hide-details
          clearable
        />
      </VCol>
      <VCol
        cols="12"
        sm="4"
        md="3"
      >
        <VSelect
          v-model="filterTeam"
          :items="teamFilterOptions"
          label="Team"
          density="compact"
          hide-details
        />
      </VCol>
      <VCol
        cols="12"
        sm="4"
        md="3"
      >
        <VSelect
          v-model="filterStatus"
          :items="statusFilterOptions"
          label="Status"
          density="compact"
          hide-details
        />
      </VCol>
    </VRow>

    <VAlert
      v-if="loadError"
      type="error"
      variant="tonal"
      class="mb-4"
      closable
      @click:close="loadError = ''"
    >
      {{ loadError }}
      <template #append>
        <VBtn
          variant="text"
          size="small"
          @click="loadJobs(true)"
        >
          Retry
        </VBtn>
      </template>
    </VAlert>

    <VCard :loading="loading">
      <div class="jobs-table-scroll">
        <VTable class="jobs-table">
          <thead>
            <tr>
              <th>Job code</th>
              <th>Client</th>
              <th>Engagement</th>
              <th>Team</th>
              <th>Category</th>
              <th>Partner</th>
              <th>EQR</th>
              <th>Manager</th>
              <th class="text-end">
                Budget hrs
              </th>
              <th>Report date</th>
              <th>Archive by</th>
              <th>Status</th>
              <th
                v-if="canEdit"
                class="col-actions"
              >
                Actions
              </th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="job in jobs"
              :key="job.id"
              :class="{ 'job-row-closed': job.status === 'closed' }"
            >
              <td class="font-weight-medium">
                {{ job.code }}
              </td>
              <td>
                {{ job.client?.full_name ?? '—' }}
                <div class="text-caption text-medium-emphasis">
                  {{ job.client?.code }}
                </div>
              </td>
              <td>{{ job.engagement }}</td>
              <td>{{ teamLabel(job) }}</td>
              <td>
                <VChip
                  size="small"
                  label
                  :color="job.entity_category === 'pie' ? 'warning' : undefined"
                >
                  {{ job.entity_category === 'pie' ? 'PIE' : 'Non-PIE' }}
                </VChip>
                <div
                  v-if="job.stock_code"
                  class="text-caption text-medium-emphasis"
                >
                  {{ job.stock_code }}
                </div>
              </td>
              <td>{{ job.partner?.full_name ?? '—' }}</td>
              <td>{{ job.eqr?.full_name ?? '—' }}</td>
              <td>{{ job.manager?.full_name ?? '—' }}</td>
              <td class="text-end">
                {{ job.budget_hours ?? '—' }}
              </td>
              <td>{{ job.report_date ?? '—' }}</td>
              <td :class="deadlineClass(job)">
                {{ job.archive_deadline ?? '—' }}
              </td>
              <td>
                <VChip
                  size="small"
                  label
                  :color="job.status === 'active' ? 'success' : 'grey'"
                >
                  {{ job.status === 'active' ? 'Active' : 'Closed' }}
                </VChip>
              </td>
              <td
                v-if="canEdit"
                class="col-actions"
              >
                <div class="d-flex flex-nowrap align-center">
                  <VBtn
                    icon
                    size="small"
                    variant="text"
                    title="Edit"
                    :aria-label="`Edit ${job.code}`"
                    @click="openEdit(job)"
                  >
                    <VIcon icon="ri-edit-line" />
                  </VBtn>
                  <VBtn
                    icon
                    size="small"
                    variant="text"
                    color="error"
                    title="Delete"
                    :aria-label="`Delete ${job.code}`"
                    @click="openDeleteConfirm(job)"
                  >
                    <VIcon icon="ri-delete-bin-line" />
                  </VBtn>
                </div>
              </td>
            </tr>
            <tr v-if="jobs.length === 0 && !loading">
              <td
                colspan="13"
                class="text-center text-medium-emphasis py-6"
              >
                <div class="mb-3">
                  {{ hasFilters ? 'No jobs match your search or filters' : 'No jobs yet' }}
                </div>
                <VBtn
                  v-if="canEdit && !hasFilters"
                  color="primary"
                  prepend-icon="ri-add-line"
                  @click="openCreate"
                >
                  Add Job
                </VBtn>
              </td>
            </tr>
          </tbody>
        </VTable>
      </div>
      <div
        v-if="!loading && jobs.length > 0"
        class="d-flex flex-wrap align-center justify-space-between gap-2 pa-4 pt-0"
      >
        <div class="d-flex align-center gap-2">
          <span class="text-caption text-medium-emphasis">
            Page {{ page }} of {{ totalPages }}
          </span>
          <VSelect
            v-model="pageSize"
            :items="pageSizeOptions"
            density="compact"
            variant="plain"
            hide-details
            style="max-width: 70px;"
            @update:model-value="onPageSizeChange"
          />
          <span class="text-caption text-medium-emphasis">per page</span>
        </div>
        <VPagination
          v-model="page"
          :length="totalPages"
          :total-visible="5"
          density="compact"
          size="small"
          @update:model-value="loadJobs(true)"
        />
      </div>
    </VCard>

    <JobFormDialog
      v-model="dialogOpen"
      :editing-job="editingJob"
      :team-options="teamOptions"
      :client-options="clientOptions"
      :staff-options="staffOptions"
      :default-team-id="filterTeam || teamOptions[0]?.value || ''"
      @saved="loadJobs(true)"
    />

    <AttendanceConfirmDialog
      v-model="deleteConfirmOpen"
      :title="`Delete job ${deleteTarget?.code}?`"
      :loading="deleting"
      :error="deleteError"
      @confirm="confirmDelete"
      @cancel="deleteConfirmOpen = false"
      @clear-error="deleteError = ''"
    >
      This removes <strong>{{ deleteTarget?.code }}</strong> ({{ deleteTarget?.engagement }}).
      Set it to Closed instead if staff have already logged time on it.
    </AttendanceConfirmDialog>
  </VContainer>
</template>

<style scoped lang="scss">
.job-row-closed {
  opacity: 0.55;
}

.jobs-table-scroll {
  overflow-x: auto;
  -webkit-overflow-scrolling: touch;
}

.jobs-table :deep(thead th),
.jobs-table :deep(tbody td) {
  vertical-align: middle;
  white-space: nowrap;
}

.jobs-table :deep(.col-actions) {
  position: sticky;
  right: 0;
  background: rgb(var(--v-theme-surface));
  width: 1%;
  z-index: 2;
  border-left: thin solid rgba(var(--v-border-color), var(--v-border-opacity));
}
</style>
