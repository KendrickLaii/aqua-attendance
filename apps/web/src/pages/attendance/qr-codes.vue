<script setup lang="ts">
import { listUnitsWithTotal } from '@/api/attendance/units'
import type { Unit } from '@/api/attendance/units'
import { listLocations } from '@/api/attendance/locations'
import type { LocationItem } from '@/api/attendance/locations'
import AttendancePaginationBar from '@/components/attendance/AttendancePaginationBar.vue'
import UnitQrDialogs from '@/components/attendance/UnitQrDialogs.vue'
import { formatApiError } from '@/utils/formatApiDetail'
import { useAutoClearAlerts } from '@/composables/useAutoClearAlert'
import { openUnitQrPrintPlaceholder, printUnitQrs } from '@/utils/printUnitQrs'

definePage({ meta: {} })

const SEARCH_DEBOUNCE_MS = 300
const pageSize = ref(40)
const pageSizeOptions = [10, 20, 40, 60, 100]
const page = ref(1)
const totalCount = ref(0)

const { ensureAccess } = useAttendanceAdminGate()

const units = ref<Unit[]>([])
const loading = ref(true)
const refreshing = ref(false)
const loadError = ref('')
const filterType = ref('')
const filterLocationId = ref<string | null>(null)
const locations = ref<LocationItem[]>([])
const showInactive = ref(false)
const searchQuery = ref('')
const qrDialogsRef = ref<InstanceType<typeof UnitQrDialogs> | null>(null)
const selectedIds = ref<Set<string>>(new Set())
const printing = ref(false)
const printError = ref('')

useAutoClearAlerts(loadError, printError)

const { brand, t } = useBranding()

const typeOptions = computed(() => [
  { title: t('Student'), value: 'student' },
  { title: 'Staff', value: 'staff' },
])

const locationName = (location: LocationItem) =>
  [location.name_en, location.name_zh].filter(Boolean).join(' · ')

const locationFilterItems = computed(() => [
  { title: 'All locations', value: null },
  ...locations.value.map(location => ({ title: locationName(location), value: location.id })),
])

const hasFilters = computed(() =>
  Boolean(searchQuery.value || filterType.value || filterLocationId.value || showInactive.value),
)

const checkedInCount = computed(() => units.value.filter(u => u.attendance_status === 'checked_in').length)
const selectedCount = computed(() => selectedIds.value.size)
const selectedById = ref<Map<string, Unit>>(new Map())
const totalPages = computed(() => Math.max(1, Math.ceil(totalCount.value / pageSize.value)))

const allVisibleSelected = computed(() =>
  units.value.length > 0 && units.value.every(u => selectedIds.value.has(u.id)),
)

const selectedUnits = computed(() =>
  [...selectedIds.value].map(id => selectedById.value.get(id)).filter((unit): unit is Unit => !!unit),
)

const pageSubtitle = computed(() => {
  if (loading.value && !refreshing.value)
    return 'Loading…'

  let label = `${totalCount.value} unit${totalCount.value === 1 ? '' : 's'} · ${checkedInCount.value} checked in on this page`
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

const emptyStateMessage = computed(() =>
  hasFilters.value ? 'No matching active units' : 'No active units found',
)

const showEmptyUnitsCta = computed(() => !hasFilters.value)

onMounted(async () => {
  if (!(await ensureAccess({ requireAdmin: false })))
    return
  await Promise.all([loadUnits(), loadLocations()])
})

async function loadLocations() {
  try {
    locations.value = await listLocations({ is_active: true, page_size: 200 })
  }
  catch (e) {
    loadError.value = formatApiError(e, 'Could not load locations. The location filter may be empty.')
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
      registered_location_id: filterLocationId.value || undefined,
      is_active: showInactive.value ? undefined : true,
      page: page.value,
      page_size: pageSize.value,
    })

    units.value = result.items
    totalCount.value = result.total

    const nextSelected = new Map(selectedById.value)

    for (const unit of units.value) {
      if (nextSelected.has(unit.id))
        nextSelected.set(unit.id, unit)
    }
    selectedById.value = nextSelected
  }
  catch (e) {
    console.error('Failed to load QR units', e)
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
  loadUnits(true, true)
})

watch(filterLocationId, () => {
  loadUnits(true, true)
})

watch(showInactive, () => {
  loadUnits(true, true)
})

function isSelected(id: string) {
  return selectedIds.value.has(id)
}

function setSelected(id: string, value: boolean) {
  const next = new Set(selectedIds.value)
  const nextUnits = new Map(selectedById.value)

  if (value) {
    next.add(id)

    const unit = units.value.find(row => row.id === id)

    if (unit)
      nextUnits.set(id, unit)
  }
  else {
    next.delete(id)
    nextUnits.delete(id)
  }

  selectedIds.value = next
  selectedById.value = nextUnits
}

function toggleSelectAllVisible() {
  if (allVisibleSelected.value) {
    const next = new Set(selectedIds.value)
    const nextUnits = new Map(selectedById.value)
    for (const unit of units.value) {
      next.delete(unit.id)
      nextUnits.delete(unit.id)
    }
    selectedIds.value = next
    selectedById.value = nextUnits

    return
  }
  const next = new Set(selectedIds.value)
  const nextUnits = new Map(selectedById.value)
  for (const unit of units.value) {
    next.add(unit.id)
    nextUnits.set(unit.id, unit)
  }
  selectedIds.value = next
  selectedById.value = nextUnits
}

function clearSelection() {
  selectedIds.value = new Set()
  selectedById.value = new Map()
}

function openQR(u: Unit) {
  qrDialogsRef.value?.openQR(u)
}

async function printSelected() {
  if (!selectedUnits.value.length)
    return

  let printWindow: Window | null = null

  try {
    printWindow = openUnitQrPrintPlaceholder()
  }
  catch (e) {
    printError.value = formatApiError(e, 'Could not open print window')

    return
  }

  printing.value = true
  printError.value = ''
  try {
    await printUnitQrs(selectedUnits.value, printWindow, t('Student'))
  }
  catch (e) {
    printError.value = formatApiError(e, 'Could not print selected QR codes')
  }
  finally {
    printing.value = false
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
          QR Codes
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
          variant="outlined"
          color="primary"
          prepend-icon="ri-group-line"
          :to="{ name: brand.key === 'cpa' ? (filterType === 'staff' ? 'attendance-staff' : 'attendance-clients') : 'attendance-units' }"
        >
          {{ brand.key === 'cpa' ? (filterType === 'staff' ? 'Staff Management' : t('Student Management')) : 'Manage units' }}
        </VBtn>
        <VBtn
          variant="tonal"
          color="primary"
          prepend-icon="ri-refresh-line"
          :loading="refreshing"
          @click="loadUnits(true)"
        >
          Refresh
        </VBtn>
      </VCol>
    </VRow>

    <VRow
      class="mb-4"
      align="center"
    >
      <VCol
        cols="12"
        sm="3"
      >
        <VTextField
          v-model="searchQuery"
          :placeholder="brand.key === 'cpa' ? 'Search name or code...' : 'Search units...'"
          prepend-inner-icon="ri-search-line"
          density="compact"
          hide-details
          clearable
        />
      </VCol>
      <VCol
        cols="12"
        sm="2"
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
        sm="3"
      >
        <VSelect
          v-model="filterLocationId"
          :items="locationFilterItems"
          label="Location"
          density="compact"
          hide-details
          clearable
        />
      </VCol>
      <VCol cols="auto">
        <VCheckbox
          v-model="showInactive"
          label="Show inactive"
          hide-details
          density="compact"
        />
      </VCol>
      <VCol
        cols="12"
        sm="5"
        class="d-flex flex-wrap align-center gap-2"
      >
        <VBtn
          variant="tonal"
          size="small"
          :prepend-icon="allVisibleSelected ? 'ri-checkbox-blank-line' : 'ri-checkbox-multiple-line'"
          :disabled="!units.length || loading"
          @click="toggleSelectAllVisible"
        >
          {{ allVisibleSelected ? 'Deselect all' : 'Select all' }}
        </VBtn>
        <VBtn
          v-if="selectedCount"
          variant="text"
          size="small"
          @click="clearSelection"
        >
          Clear ({{ selectedCount }})
        </VBtn>
        <VBtn
          color="primary"
          size="small"
          prepend-icon="ri-printer-line"
          :disabled="!selectedCount"
          :loading="printing"
          @click="printSelected"
        >
          Print selected{{ selectedCount ? ` (${selectedCount})` : '' }}
        </VBtn>
      </VCol>
      <VCol
        v-if="listCaption"
        cols="auto"
        class="ms-sm-auto"
      >
        <span class="text-caption text-medium-emphasis">{{ listCaption }}</span>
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

    <VAlert
      v-if="printError"
      type="error"
      variant="tonal"
      class="mb-4"
      closable
      @click:close="printError = ''"
    >
      {{ printError }}
    </VAlert>

    <VRow v-if="loading && !refreshing">
      <VCol
        cols="12"
        class="text-center py-12"
      >
        <VProgressCircular
          indeterminate
          color="primary"
          size="48"
        />
      </VCol>
    </VRow>

    <div
      v-else-if="units.length === 0 && !loadError"
      class="text-center text-medium-emphasis py-12"
    >
      <div class="mb-3">
        {{ emptyStateMessage }}
      </div>
      <VBtn
        v-if="showEmptyUnitsCta"
        color="primary"
        prepend-icon="ri-group-line"
        :to="{ name: brand.key === 'cpa' ? 'attendance-clients' : 'attendance-units' }"
      >
        {{ brand.key === 'cpa' ? t('Student Management') : 'Go to Unit Management' }}
      </VBtn>
    </div>

    <VRow v-else-if="!loadError">
      <VCol
        v-for="u in units"
        :key="u.id"
        cols="12"
        sm="6"
        md="4"
        lg="3"
      >
        <UnitQrCard
          :unit="u"
          :selected="isSelected(u.id)"
          @update:selected="setSelected(u.id, $event)"
          @open-detail="openQR(u)"
        />
      </VCol>
    </VRow>

    <AttendancePaginationBar
      v-if="totalCount > 0"
      v-model:page="page"
      v-model:page-size="pageSize"
      :total-pages="totalPages"
      :page-size-options="pageSizeOptions"
      class="mt-4"
      @change="loadUnits(true)"
    />

    <UnitQrDialogs
      ref="qrDialogsRef"
      @rotated="loadUnits(true)"
    />
  </VContainer>
</template>
