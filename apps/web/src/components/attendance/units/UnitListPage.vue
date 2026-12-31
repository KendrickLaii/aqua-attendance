<script setup lang="ts">
import { deleteUnit, listUnitsWithTotal } from '@/api/attendance/units'
import type { Unit } from '@/api/attendance/units'
import { listLocations } from '@/api/attendance/locations'
import type { LocationItem } from '@/api/attendance/locations'
import { type StaffLoginLink, getStaffLoginLinks } from '@/api/attendance/timesheets'
import UnitQrDialogs from '@/components/attendance/UnitQrDialogs.vue'
import ClientImportDialog from '@/components/attendance/units/ClientImportDialog.vue'
import UnitFormDialog from '@/components/attendance/units/UnitFormDialog.vue'
import { formatLastAttendance } from '@/utils/attendanceDisplay'
import { formatApiError } from '@/utils/formatApiDetail'
import { useAutoClearAlerts } from '@/composables/useAutoClearAlert'
import { useBranding } from '@/composables/useBranding'
import { useFeatureFlags } from '@/composables/useFeatureFlags'
import { useJobFilterOptions } from '@/composables/useJobFilterOptions'

const props = defineProps<{
  fixedType?: 'student' | 'staff'
}>()

const { brand, t } = useBranding()
const { featureFlags } = useFeatureFlags()
const showClientListing = computed(() => props.fixedType === 'student' && brand.value.key === 'cpa' && featureFlags.value.jobManagement)

const showEmployeeId = computed(() => props.fixedType === 'staff' && brand.value.key === 'cpa')
const showLoginLinks = computed(() => props.fixedType === 'staff' && brand.value.key === 'cpa' && featureFlags.value.jobManagement)
const showEmployment = computed(() => props.fixedType !== 'student')
const showAttendanceUi = computed(() => featureFlags.value.officeScanBilling)
const loginLinks = ref<Map<string, StaffLoginLink> | null>(null)

async function loadLoginLinks() {
  try {
    loginLinks.value = new Map((await getStaffLoginLinks()).map(link => [link.staff_unit_id, link]))
  }
  catch {
    loginLinks.value = null
  }
}

function listingLabel(unit: Unit) {
  const profile = unit.student_profile

  const category = profile?.entity_category === 'pie'
    ? 'PIE (Listed)'
    : profile?.entity_category === 'non_pie'
      ? 'Non-PIE'
      : ''

  const stock = profile?.stock_code ?? ''

  return [category, stock].filter(Boolean).join(' · ') || '-'
}

const showClientImport = computed(() => props.fixedType === 'student' && brand.value.key === 'cpa')
const importDialogOpen = ref(false)

const pageTitle = computed(() => {
  if (props.fixedType === 'student')
    return t('Student Management')
  if (props.fixedType === 'staff')
    return 'Staff Management'

  return 'Unit Management'
})

const addLabel = computed(() => {
  if (props.fixedType === 'student')
    return t('Add Student')
  if (props.fixedType === 'staff')
    return 'Add Staff'

  return 'Add Unit'
})

const pageSize = ref(40)
const pageSizeOptions = [10, 20, 40, 60, 100]
const SEARCH_DEBOUNCE_MS = 300

const { ensureAccess } = useAttendanceAdminGate()

const units = ref<Unit[]>([])
const locations = ref<LocationItem[]>([])
const totalCount = ref(0)
const page = ref(1)
const loading = ref(true)
const refreshing = ref(false)
const loadError = ref('')

useAutoClearAlerts(loadError)

const { gradeOptions, loadFilterOptions } = useJobFilterOptions(message => {
  loadError.value = message
})

const dialogOpen = ref(false)
const editingUnit = ref<Unit | null>(null)
const correctionDialog = ref(false)
const correctionTarget = ref<Unit | null>(null)

const searchQuery = ref('')
const filterType = ref(props.fixedType ?? '')
const filterActive = ref('')
const filterAttendance = ref('')
const filterEmployment = ref('')
const filterLocation = ref('')
const filterGrade = ref('')
const filterEntityCategory = ref('')
const filterStaffStatus = ref('')
const qrDialogsRef = ref<InstanceType<typeof UnitQrDialogs> | null>(null)

const deleteConfirmOpen = ref(false)
const deleteTarget = ref<Unit | null>(null)
const deleting = ref(false)
const deleteError = ref('')

const statusOptions = [
  { title: 'Active', value: 'active' },
  { title: 'Inactive', value: 'inactive' },
  { title: 'Suspended', value: 'suspended' },
]

const typeOptions = computed(() => [
  { title: t('Student'), value: 'student' },
  { title: 'Staff', value: 'staff' },
])

const activeFilterOptions = [
  { title: 'All statuses', value: '' },
  { title: 'Active only', value: 'active' },
  { title: 'Inactive only', value: 'inactive' },
]

const attendanceFilterOptions = [
  { title: 'All attendance', value: '' },
  { title: 'Checked in', value: 'checked_in' },
  { title: 'Checked out', value: 'checked_out' },
]

const employmentFilterOptions = [
  { title: 'All employment', value: '' },
  { title: 'Full-time', value: 'full_time' },
  { title: 'Part-time', value: 'part_time' },
]

const entityCategoryFilterOptions = [
  { title: 'All categories', value: '' },
  { title: 'PIE (Listed)', value: 'pie' },
  { title: 'Non-PIE', value: 'non_pie' },
]

const staffStatusFilterOptions = [
  { title: 'All staff', value: '' },
  { title: 'Employee ID not set', value: 'missing_employee_id' },
  { title: 'PIN not set', value: 'pin_not_set' },
  { title: 'No login account', value: 'no_login' },
  { title: 'Office login off', value: 'office_login_off' },
]

const searchPlaceholder = computed(() => {
  if (props.fixedType === 'staff')
    return showEmployeeId.value ? 'Search name, code or Employee ID...' : 'Search staff...'
  if (props.fixedType === 'student')
    return t('Search students...')

  return t('Search units...')
})

const locationOptions = computed(() =>
  locations.value
    .filter(loc => loc.is_active)
    .map(loc => ({
      title: loc.name_en || loc.name_zh || loc.code || loc.id,
      value: loc.id,
    })),
)

const teamFilterOptions = computed(() => [
  { title: t('All locations'), value: '' },
  ...locationOptions.value,
])

const defaultLocationId = computed(() => locations.value[0]?.id ?? '')

const totalPages = computed(() => Math.max(1, Math.ceil(totalCount.value / pageSize.value)))

const pageSubtitle = computed(() => {
  if (loading.value && !refreshing.value)
    return 'Loading…'

  const total = totalCount.value
  let label = `${total} unit${total === 1 ? '' : 's'}`
  if (filterAttendance.value === 'checked_in')
    label += ' · checked in'
  else if (filterAttendance.value === 'checked_out')
    label += ' · checked out'
  if (totalPages.value > 1)
    label += ` · page ${page.value} of ${totalPages.value}`

  return label
})

const listCaption = computed(() => {
  if (loading.value || totalCount.value === 0)
    return ''

  const from = (page.value - 1) * pageSize.value + 1
  const to = from + units.value.length - 1

  if (totalCount.value <= pageSize.value)
    return `${totalCount.value} unit${totalCount.value === 1 ? '' : 's'}`

  return `${from}–${to} of ${totalCount.value}`
})

const showEmptyCreateCta = computed(() =>
  !searchQuery.value && !filterActive.value && !filterAttendance.value && !filterLocation.value && !filterGrade.value
  && !filterEntityCategory.value && !filterStaffStatus.value
  && (filterType.value === (props.fixedType ?? '')),
)

onMounted(async () => {
  if (!(await ensureAccess({ requireAdmin: props.fixedType === 'staff' })))
    return
  watch(showLoginLinks, show => {
    if (show) {
      loadLoginLinks()
      loadFilterOptions()
    }
  }, { immediate: true })
  await loadLocations()
  await loadUnits()
})

function refreshList() {
  if (showLoginLinks.value)
    loadLoginLinks()
  loadUnits(true)
}

async function loadLocations() {
  try {
    locations.value = await listLocations({ is_active: true, page_size: 200 })
  }
  catch (e) {
    locations.value = []
    loadError.value = formatApiError(e, 'Could not load locations. Campus fields on the unit form may be incomplete.')
  }
}

async function loadUnits(isRefresh = false, resetPage = false) {
  const softRefresh = isRefresh === true

  if (resetPage)
    page.value = 1
  if (softRefresh)
    refreshing.value = true
  else
    loading.value = true
  loadError.value = ''
  try {
    const result = await listUnitsWithTotal({
      search: searchQuery.value || undefined,
      unit_type: filterType.value || undefined,
      is_active: filterActive.value === 'active' ? true : filterActive.value === 'inactive' ? false : undefined,
      attendance_status: filterAttendance.value === 'checked_in' || filterAttendance.value === 'checked_out'
        ? filterAttendance.value
        : undefined,
      employment_type: filterEmployment.value === 'part_time' || filterEmployment.value === 'full_time'
        ? filterEmployment.value
        : undefined,
      registered_location_id: filterLocation.value || undefined,
      audit_grade_id: filterGrade.value || undefined,
      entity_category: filterEntityCategory.value === 'pie' || filterEntityCategory.value === 'non_pie'
        ? filterEntityCategory.value
        : undefined,
      staff_status: filterStaffStatus.value === 'missing_employee_id'
        || filterStaffStatus.value === 'pin_not_set'
        || filterStaffStatus.value === 'no_login'
        || filterStaffStatus.value === 'office_login_off'
        ? filterStaffStatus.value
        : undefined,
      page: page.value,
      page_size: pageSize.value,
    })

    units.value = result.items
    totalCount.value = result.total
  }
  catch (e) {
    console.error('Failed to load units', e)
    loadError.value = formatApiError(e, 'Failed to load units. Please try again.')
  }
  finally {
    loading.value = false
    refreshing.value = false
  }
}

const debouncedLoadUnits = useDebounceFn(() => loadUnits(true, true), SEARCH_DEBOUNCE_MS)

watch(searchQuery, () => {
  debouncedLoadUnits()
})

watch(filterType, () => {
  if (filterType.value === 'student')
    filterEmployment.value = ''
  loadUnits(true, true)
})

watch(filterActive, () => {
  loadUnits(true, true)
})

watch(filterAttendance, () => {
  loadUnits(true, true)
})

watch(filterEmployment, () => {
  loadUnits(true, true)
})

watch([filterLocation, filterGrade, filterEntityCategory, filterStaffStatus], () => {
  loadUnits(true, true)
})

function onPageSizeChange() {
  page.value = 1
  loadUnits(true)
}

function openCreate() {
  editingUnit.value = null
  dialogOpen.value = true
}

function openEdit(p: Unit) {
  editingUnit.value = p
  dialogOpen.value = true
}

function openDeleteConfirm(p: Unit) {
  deleteError.value = ''
  deleteTarget.value = p
  deleteConfirmOpen.value = true
}

function closeDeleteConfirm() {
  deleteConfirmOpen.value = false
  deleteError.value = ''
  deleteTarget.value = null
}

async function confirmDelete() {
  if (!deleteTarget.value)
    return

  deleting.value = true
  deleteError.value = ''
  try {
    await deleteUnit(deleteTarget.value.id)
    closeDeleteConfirm()
    await loadUnits(true)
  }
  catch (e: unknown) {
    deleteError.value = formatApiError(e, 'Could not delete unit')
  }
  finally {
    deleting.value = false
  }
}

function openQR(p: Unit) {
  qrDialogsRef.value?.openQR(p)
}

function openManualCorrection(p: Unit) {
  correctionTarget.value = p
  correctionDialog.value = true
}

function typeColor(type: string) {
  return type === 'staff' ? 'info' : 'success'
}

function typeLabel(type: string) {
  if (type === 'student')
    return t('Student')
  if (type === 'staff')
    return 'Staff'

  return type
}

function employmentTypeLabel(value: string | null | undefined) {
  if (value === 'full_time')
    return 'Full-time'
  if (value === 'part_time')
    return 'Part-time'

  return '—'
}

function locationLabel(location: Unit['registered_location']) {
  if (!location)
    return '—'

  return location.name_en || location.name_zh || location.code || '—'
}

function scanLocationsLabel(p: Unit) {
  if (!p.scan_locations?.length)
    return '—'

  return p.scan_locations
    .map(loc => loc.name_en || loc.name_zh || loc.code || '')
    .filter(Boolean)
    .join(', ')
}

function statusColor(status: string) {
  if (status === 'active')
    return 'success'
  if (status === 'suspended')
    return 'warning'

  return 'grey'
}

function statusLabel(status: string) {
  return statusOptions.find(o => o.value === status)?.title ?? status
}

function rowStatusChip(p: Unit) {
  if (!p.is_active) {
    return {
      color: 'grey',
      label: 'Disabled',
      title: `Deactivated for attendance — record status: ${statusLabel(p.status)}`,
    }
  }

  return {
    color: statusColor(p.status),
    label: statusLabel(p.status),
    title: undefined as string | undefined,
  }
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
          {{ pageTitle }}
        </div>
        <div class="text-body-2 text-medium-emphasis">
          {{ pageSubtitle }}
        </div>
        <div
          v-if="showLoginLinks"
          class="text-body-2 text-medium-emphasis"
        >
          Staff records hold each person's details and staff PIN. Link a login account in
          <RouterLink :to="{ name: 'attendance-users' }">
            User Management
          </RouterLink>
          for office sign-in, timesheets, and approvals.
        </div>
      </VCol>
      <VCol
        cols="12"
        sm="4"
        class="d-flex flex-wrap justify-sm-end gap-2"
      >
        <VBtn
          v-if="showAttendanceUi"
          variant="outlined"
          color="primary"
          prepend-icon="ri-qr-code-line"
          :to="{ name: 'attendance-qr-codes' }"
        >
          QR Codes
        </VBtn>
        <VBtn
          variant="tonal"
          color="primary"
          prepend-icon="ri-refresh-line"
          :loading="refreshing"
          @click="refreshList"
        >
          Refresh
        </VBtn>
        <VBtn
          v-if="showClientImport"
          variant="outlined"
          color="primary"
          prepend-icon="ri-upload-2-line"
          @click="importDialogOpen = true"
        >
          Import
        </VBtn>
        <VBtn
          color="primary"
          prepend-icon="ri-add-line"
          @click="openCreate"
        >
          {{ addLabel }}
        </VBtn>
      </VCol>
    </VRow>

    <!-- Attendance filter uses server-side attendance_status — see GET /api/units -->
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
          :placeholder="searchPlaceholder"
          prepend-inner-icon="ri-search-line"
          density="compact"
          hide-details
          clearable
        />
      </VCol>
      <VCol
        v-if="!fixedType"
        cols="12"
        sm="4"
        md="3"
      >
        <VSelect
          v-model="filterType"
          :items="[{ title: 'All Types', value: '' }, ...typeOptions]"
          label="Type"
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
          v-model="filterLocation"
          :items="teamFilterOptions"
          :label="t('Location')"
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
          v-model="filterActive"
          :items="activeFilterOptions"
          label="Active status"
          density="compact"
          hide-details
        />
      </VCol>
      <VCol
        v-if="showAttendanceUi"
        cols="12"
        sm="4"
        md="3"
      >
        <VSelect
          v-model="filterAttendance"
          :items="attendanceFilterOptions"
          label="Attendance"
          density="compact"
          hide-details
        />
      </VCol>
      <VCol
        v-if="showEmployment"
        cols="12"
        sm="4"
        md="3"
      >
        <VSelect
          v-model="filterEmployment"
          :items="employmentFilterOptions"
          label="Employment"
          density="compact"
          hide-details
        />
      </VCol>
      <VCol
        v-if="showClientListing"
        cols="12"
        sm="4"
        md="3"
      >
        <VSelect
          v-model="filterEntityCategory"
          :items="entityCategoryFilterOptions"
          label="Entity Category"
          density="compact"
          hide-details
        />
      </VCol>
      <VCol
        v-if="showEmployeeId"
        cols="12"
        sm="4"
        md="3"
      >
        <VSelect
          v-model="filterStaffStatus"
          :items="staffStatusFilterOptions"
          label="Staff status"
          density="compact"
          hide-details
        />
      </VCol>
      <VCol
        v-if="showLoginLinks"
        cols="12"
        sm="4"
        md="3"
      >
        <VSelect
          v-model="filterGrade"
          :items="gradeOptions"
          label="Firm Grade"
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
          @click="loadUnits(true)"
        >
          Retry
        </VBtn>
      </template>
    </VAlert>

    <VCard :loading="loading">
      <VCardTitle class="d-flex align-center justify-space-between flex-wrap gap-2">
        <span>Units</span>
        <span
          v-if="listCaption"
          class="text-caption text-medium-emphasis"
        >
          {{ listCaption }}
        </span>
      </VCardTitle>
      <div class="units-table-scroll">
        <VTable class="units-table">
          <thead>
            <tr>
              <th width="100">
                Code
              </th>
              <th width="130">
                Full Name
              </th>
              <th
                v-if="showEmployeeId"
                width="140"
              >
                Employee ID
              </th>
              <th
                v-if="showLoginLinks"
                width="160"
              >
                Login account
              </th>
              <th width="80">
                Type
              </th>
              <th width="120">
                {{ showLoginLinks ? 'Team' : 'Registered location' }}
              </th>
              <th width="120">
                {{ showLoginLinks ? 'Attendance teams' : 'Scan locations' }}
              </th>
              <th
                v-if="showEmployment"
                width="100"
              >
                Employment
              </th>
              <th width="90">
                Status
              </th>
              <th
                v-if="showAttendanceUi"
                width="180"
              >
                Last check-in / out
              </th>
              <th
                class="col-phone"
                width="110"
              >
                Phone
              </th>
              <th
                class="col-school"
                width="130"
              >
                {{ showClientListing ? 'Entity / HKEX' : 'School / Class' }}
              </th>
              <th class="col-actions">
                Actions
              </th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="p in units"
              :key="p.id"
              :class="{ 'unit-row-inactive': !p.is_active }"
            >
              <td class="font-weight-medium">
                {{ p.code }}
              </td>
              <td>{{ p.full_name }}</td>
              <td v-if="showEmployeeId">
                <div
                  v-if="p.staff_profile?.employee_id?.trim()"
                  class="text-body-2 text-break"
                >
                  {{ p.staff_profile.employee_id }}
                </div>
                <div
                  v-else-if="p.staff_profile?.shift_pin_set"
                  class="text-warning"
                >
                  <div class="text-body-2 font-weight-medium">
                    <VIcon
                      icon="ri-error-warning-line"
                      size="16"
                    />
                    Not set
                  </div>
                  <div class="text-caption">
                    Cannot use staff PIN
                  </div>
                </div>
                <span
                  v-else
                  class="text-medium-emphasis"
                >Not set</span>
              </td>
              <td v-if="showLoginLinks">
                <template v-if="!loginLinks">
                  —
                </template>
                <template v-else-if="loginLinks.get(p.id)">
                  <div class="text-body-2 text-break">
                    {{ loginLinks.get(p.id)?.username }}
                  </div>
                  <div class="text-caption text-medium-emphasis">
                    {{ loginLinks.get(p.id)?.role }}{{ loginLinks.get(p.id)?.is_hr_reviewer ? ' · HR' : '' }}{{ loginLinks.get(p.id)?.is_active ? '' : ' · office login off' }}
                  </div>
                </template>
                <span
                  v-else
                  class="text-medium-emphasis"
                >No login account</span>
              </td>
              <td>
                <VChip
                  :color="typeColor(p.unit_type)"
                  size="small"
                  label
                >
                  {{ p.unit_type === 'student' ? t('Student') : typeLabel(p.unit_type) }}
                </VChip>
              </td>
              <td>{{ locationLabel(p.registered_location) }}</td>
              <td class="col-school">
                {{ scanLocationsLabel(p) }}
              </td>
              <td v-if="showEmployment">
                <span v-if="p.unit_type === 'staff'">{{ employmentTypeLabel(p.staff_profile?.employment_type) }}</span>
                <span
                  v-else
                  class="text-medium-emphasis"
                >—</span>
              </td>
              <td>
                <VChip
                  :color="rowStatusChip(p).color"
                  size="small"
                  label
                  :title="rowStatusChip(p).title"
                >
                  {{ rowStatusChip(p).label }}
                </VChip>
              </td>
              <td v-if="showAttendanceUi">
                <div
                  class="text-caption"
                  :class="p.last_event_at && p.attendance_status === 'checked_in' ? 'text-success' : 'text-medium-emphasis'"
                >
                  {{ formatLastAttendance(p, { compact: true }) }}
                </div>
              </td>
              <td class="col-phone">
                {{ p.phone || '-' }}
              </td>
              <td class="col-school">
                {{ showClientListing ? listingLabel(p) : (p.student_profile?.school_name ? `${p.student_profile.school_name} / ${p.student_profile.grade_class || '-'}` : '-') }}
              </td>
              <td class="col-actions">
                <div class="d-flex flex-nowrap align-center">
                  <VBtn
                    v-if="showAttendanceUi"
                    icon
                    size="small"
                    variant="text"
                    color="primary"
                    :disabled="!p.is_active"
                    :title="p.is_active ? 'QR Code' : 'QR unavailable — unit is inactive'"
                    :aria-label="`View QR code for ${p.full_name}`"
                    @click="openQR(p)"
                  >
                    <VIcon icon="ri-qr-code-line" />
                  </VBtn>
                  <VBtn
                    v-if="showAttendanceUi"
                    icon
                    size="small"
                    variant="text"
                    color="info"
                    title="Manual"
                    :aria-label="`Manual correction for ${p.full_name}`"
                    @click="openManualCorrection(p)"
                  >
                    <VIcon icon="ri-edit-box-line" />
                  </VBtn>
                  <VBtn
                    icon
                    size="small"
                    variant="text"
                    title="Edit"
                    :aria-label="`Edit ${p.full_name}`"
                    @click="openEdit(p)"
                  >
                    <VIcon icon="ri-edit-line" />
                  </VBtn>
                  <VBtn
                    icon
                    size="small"
                    variant="text"
                    color="error"
                    title="Delete"
                    :aria-label="`Delete ${p.full_name}`"
                    @click="openDeleteConfirm(p)"
                  >
                    <VIcon icon="ri-delete-bin-line" />
                  </VBtn>
                </div>
              </td>
            </tr>
            <tr v-if="units.length === 0 && !loading">
              <td
                :colspan="(showLoginLinks ? 11 : 8) + (showEmployeeId ? 1 : 0) - (showAttendanceUi ? 0 : 1) - (showEmployment ? 0 : 1)"
                class="text-center text-medium-emphasis py-6"
              >
                <div class="mb-3">
                  {{ searchQuery || filterActive || filterAttendance || filterGrade || (filterType && filterType !== fixedType) ? 'No units match your search or filters' : 'No units yet' }}
                </div>
                <VBtn
                  v-if="showEmptyCreateCta"
                  color="primary"
                  prepend-icon="ri-add-line"
                  @click="openCreate"
                >
                  {{ addLabel }}
                </VBtn>
              </td>
            </tr>
          </tbody>
        </VTable>
      </div>
      <div
        v-if="!loading && units.length > 0"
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
          @update:model-value="loadUnits(true)"
        />
      </div>
      <div class="text-caption text-medium-emphasis px-4 pb-3 d-md-none">
        Swipe sideways to see more columns. Phone and school are hidden on small screens.
      </div>
    </VCard>

    <ClientImportDialog
      v-if="showClientImport"
      v-model="importDialogOpen"
      @imported="loadUnits(true)"
    />

    <UnitFormDialog
      v-model="dialogOpen"
      :editing-unit="editingUnit"
      :location-options="locationOptions"
      :default-location-id="defaultLocationId"
      :locked-type="fixedType"
      @saved="loadUnits(true)"
    />

    <AttendanceConfirmDialog
      v-model="deleteConfirmOpen"
      :title="`Delete ${deleteTarget?.full_name}?`"
      :loading="deleting"
      :error="deleteError"
      @confirm="confirmDelete"
      @cancel="closeDeleteConfirm"
      @clear-error="deleteError = ''"
    >
      This will permanently remove
      <strong>{{ deleteTarget?.full_name }}</strong> ({{ deleteTarget?.code }}).
      People with attendance, enrollments, invoices, or payroll cannot be deleted — set them inactive instead.
      This action cannot be undone.
    </AttendanceConfirmDialog>

    <UnitQrDialogs
      ref="qrDialogsRef"
      @rotated="loadUnits(true)"
    />

    <ManualCorrectionDialog
      v-model="correctionDialog"
      :unit="correctionTarget"
      @saved="loadUnits(true)"
    />
  </VContainer>
</template>

<style scoped lang="scss">
.unit-row-inactive {
  opacity: 0.55;
}

.units-table-scroll {
  overflow-x: auto;
  -webkit-overflow-scrolling: touch;
}

.units-table :deep(thead th),
.units-table :deep(tbody td) {
  vertical-align: middle;
  white-space: nowrap;
}

.units-table :deep(.col-actions) {
  position: sticky;
  right: 0;
  background: rgb(var(--v-theme-surface));
  white-space: nowrap;
  width: 1%;
  z-index: 2;
  border-left: thin solid rgba(var(--v-border-color), var(--v-border-opacity));
}

.units-table :deep(thead th.col-actions) {
  z-index: 3;
}

@media (max-width: 960px) {
  .units-table :deep(.col-phone),
  .units-table :deep(.col-school) {
    display: none;
  }
}
</style>
