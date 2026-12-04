<script setup lang="ts">
import { useAttendanceAuthStore } from '@/stores/useAttendanceAuthStore'
import { getAttendanceDayStats, listAttendanceWithTotal } from '@/api/attendance/events'
import { listAllUnits } from '@/api/attendance/units'
import type { Unit } from '@/api/attendance/units'
import { type BusinessHours, listLocations } from '@/api/attendance/locations'
import { getAutoCheckoutStatus, triggerAutoCheckout } from '@/api/attendance/autoCheckout'
import type { AttendanceEvent } from '@/api/attendance/events'
import { ATTENDANCE_TIMEZONE, formatAttendanceDateLabel, formatAttendanceDateTime, formatAttendanceTime, getTodayRangeIso } from '@/utils/attendanceDisplay'
import { formatApiError } from '@/utils/formatApiDetail'
import { useAutoClearAlerts } from '@/composables/useAutoClearAlert'

definePage({ meta: {} })

const RECENT_EVENTS_LIMIT = 20

const authStore = useAttendanceAuthStore()
const router = useRouter()
const { brand, t } = useBranding()

const recentEvents = ref<AttendanceEvent[]>([])
const presentStudentCount = ref(0)
const presentStaffCount = ref(0)
const todayCheckInsStudent = ref(0)
const todayCheckInsStaff = ref(0)
const todayCheckOutsStudent = ref(0)
const todayCheckOutsStaff = ref(0)
const activeStudentCount = ref(0)
const activeStaffCount = ref(0)
const loading = ref(true)
const refreshing = ref(false)
const loadError = ref('')
const todayLabel = ref(formatAttendanceDateLabel())
const todayEventTotal = ref(0)
const stillCheckedInCount = ref(0)
const autoCheckoutEnabled = ref(false)
const autoCheckoutLoading = ref(false)
const autoCheckoutResult = ref('')

useAutoClearAlerts(loadError, autoCheckoutResult)

const autoCheckoutDialog = ref(false)
const autoCheckoutCandidates = ref<Unit[]>([])
const autoCheckoutSelectedIds = ref<string[]>([])
const autoCheckoutCandidatesLoading = ref(false)
const autoCheckoutDialogError = ref('')

/** location_id → today's close "HH:MM" (null = closed / unknown) */
const locationCloseById = ref<Record<string, string | null>>({})

type OnSiteKind = 'on_site_today' | 'past_closing' | 'possible_missed'

const allCandidatesSelected = computed(() =>
  autoCheckoutCandidates.value.length > 0
  && autoCheckoutSelectedIds.value.length === autoCheckoutCandidates.value.length)

const autoCheckoutSaveLabel = computed(() =>
  `Close day for ${autoCheckoutSelectedIds.value.length} selected`)

/** Auto-checkout off → the same dialog opens as a read-only "who is on site" review. */
const onSiteReadonly = computed(() => !autoCheckoutEnabled.value)

const onSiteDialogTitle = computed(() =>
  onSiteReadonly.value ? 'Currently on site' : 'Day-end checkout')

function toggleSelectAllCandidates() {
  autoCheckoutSelectedIds.value = allCandidatesSelected.value
    ? []
    : autoCheckoutCandidates.value.map(p => p.id)
}

const recentEventsCaption = computed(() => {
  if (todayEventTotal.value === 0)
    return ''

  const shown = recentEvents.value.length
  if (todayEventTotal.value > shown)
    return `Showing latest ${shown} of ${todayEventTotal.value} events today`

  return `Showing all ${todayEventTotal.value} events today`
})

const todayCheckInsTotal = computed(() => todayCheckInsStudent.value + todayCheckInsStaff.value)
const todayCheckOutsTotal = computed(() => todayCheckOutsStudent.value + todayCheckOutsStaff.value)
const presentTotal = computed(() => presentStudentCount.value + presentStaffCount.value)
const activeTotal = computed(() => activeStudentCount.value + activeStaffCount.value)

const pageSubtitle = computed(() => {
  if (loading.value && !refreshing.value)
    return 'Loading…'

  return todayLabel.value
})

const presentStatCards = computed(() => [
  {
    label: t('Students present'),
    value: String(presentStudentCount.value),
    hint: 'currently checked in',
    icon: 'ri-graduation-cap-line',
    color: 'success',
  },
  {
    label: 'Staff present',
    value: String(presentStaffCount.value),
    hint: 'currently checked in',
    icon: 'ri-user-line',
    color: 'info',
  },
  {
    label: 'Check-ins today',
    value: String(todayCheckInsTotal.value),
    hint: `${todayCheckInsStudent.value} ${t('students')} · ${todayCheckInsStaff.value} staff`,
    icon: 'ri-login-circle-line',
    color: 'primary',
  },
  {
    label: 'Check-outs today',
    value: String(todayCheckOutsTotal.value),
    hint: `${todayCheckOutsStudent.value} ${t('students')} · ${todayCheckOutsStaff.value} staff`,
    icon: 'ri-logout-circle-line',
    color: 'warning',
  },
])

const summaryStatCards = computed(() => [
  {
    label: 'On site now',
    value: String(presentTotal.value),
    hint: `${presentStudentCount.value} ${t('students')} · ${presentStaffCount.value} staff`,
    icon: 'ri-map-pin-user-line',
    color: 'success',
  },
  {
    label: 'Events today',
    value: String(todayEventTotal.value),
    hint: recentEventsCaption.value || 'all event types',
    icon: 'ri-file-list-3-line',
    color: 'primary',
  },
  {
    label: 'Active units',
    value: String(activeTotal.value),
    hint: `${activeStudentCount.value} ${t('students')} · ${activeStaffCount.value} staff`,
    icon: 'ri-group-line',
    color: 'secondary',
  },
  {
    label: 'Day-end list',
    value: String(stillCheckedInCount.value),
    hint: stillCheckedInCount.value > 0 ? 'open check-ins to review' : 'nobody on site',
    icon: 'ri-time-line',
    color: stillCheckedInCount.value > 0 ? 'warning' : 'success',
  },
])

function isLastEventToday(lastEventAt: string | null | undefined): boolean {
  if (!lastEventAt)
    return false

  const today = getTodayRangeIso().dateKey

  const eventDay = new Intl.DateTimeFormat('en-CA', {
    timeZone: ATTENDANCE_TIMEZONE,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(new Date(lastEventAt))

  return eventDay === today
}

function weekdayKey(now = new Date()): string {
  return new Intl.DateTimeFormat('en-US', {
    timeZone: ATTENDANCE_TIMEZONE,
    weekday: 'long',
  }).format(now).toLowerCase()
}

function parseCloseFromBusinessHours(hours: BusinessHours | string | null | undefined): string | null {
  if (!hours || typeof hours === 'string')
    return null

  const day = hours[weekdayKey()]
  if (!day || typeof day !== 'object')
    return null

  const close = day.close

  return typeof close === 'string' && /^\d{1,2}:\d{2}$/.test(close) ? close : null
}

function currentMinutesInTz(now = new Date()): number {
  const parts = new Intl.DateTimeFormat('en-US', {
    timeZone: ATTENDANCE_TIMEZONE,
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).formatToParts(now)

  const hour = Number(parts.find(p => p.type === 'hour')?.value ?? 0) % 24
  const minute = Number(parts.find(p => p.type === 'minute')?.value ?? 0)

  return hour * 60 + minute
}

function closeToMinutes(close: string): number {
  const [h, m] = close.split(':').map(Number)

  return h * 60 + m
}

function isPastLocationClose(unit: Unit, now = new Date()): boolean {
  const locationId = unit.registered_location_id
  const close = locationCloseById.value[locationId]
  if (!close)
    return false

  return currentMinutesInTz(now) >= closeToMinutes(close)
}

function onSiteKind(unit: Unit): OnSiteKind {
  if (!isLastEventToday(unit.last_event_at))
    return 'possible_missed'
  if (isPastLocationClose(unit))
    return 'past_closing'

  return 'on_site_today'
}

function teamName(unit: Unit): string {
  const location = unit.registered_location

  return location?.name_en || location?.name_zh || location?.code || ''
}

function onSiteWhen(unit: Unit): string {
  if (!unit.last_event_at)
    return ''
  if (isLastEventToday(unit.last_event_at))
    return formatAttendanceTime(unit.last_event_at)

  return formatAttendanceDateTime(unit.last_event_at)
}

function shouldDefaultSelect(unit: Unit): boolean {
  const kind = onSiteKind(unit)

  return kind === 'possible_missed' || kind === 'past_closing'
}
async function loadDashboard(isRefresh = false) {
  if (isRefresh)
    refreshing.value = true
  else
    loading.value = true
  loadError.value = ''
  try {
    todayLabel.value = formatAttendanceDateLabel()

    const range = getTodayRangeIso()

    const [eventsResult, dayStats, units, checkoutStatus] = await Promise.all([
      listAttendanceWithTotal({ date_from: range.date_from, date_to: range.date_to, page_size: RECENT_EVENTS_LIMIT }),
      getAttendanceDayStats({ date_from: range.date_from, date_to: range.date_to }),
      listAllUnits({ is_active: true }),
      getAutoCheckoutStatus().catch(() => ({ still_checked_in_count: 0, enabled: false })),
    ])

    const events = eventsResult.items

    todayEventTotal.value = dayStats.total
    recentEvents.value = events
    presentStudentCount.value = units.filter(u => u.unit_type === 'student' && u.attendance_status === 'checked_in').length
    presentStaffCount.value = units.filter(u => u.unit_type === 'staff' && u.attendance_status === 'checked_in').length
    activeStudentCount.value = units.filter(u => u.unit_type === 'student').length
    activeStaffCount.value = units.filter(u => u.unit_type === 'staff').length
    todayCheckInsStudent.value = dayStats.check_ins_student
    todayCheckInsStaff.value = dayStats.check_ins_staff
    todayCheckOutsStudent.value = dayStats.check_outs_student
    todayCheckOutsStaff.value = dayStats.check_outs_staff
    stillCheckedInCount.value = checkoutStatus.still_checked_in_count
    autoCheckoutEnabled.value = checkoutStatus.enabled === true
  }
  catch (e) {
    console.error('Failed to load dashboard', e)
    loadError.value = formatApiError(e, 'Failed to load dashboard data. Please try again.')
  }
  finally {
    loading.value = false
    refreshing.value = false
  }
}

onMounted(async () => {
  authStore.restoreSession()
  if (!authStore.isLoggedIn) {
    router.replace({ name: 'attendance-login' })

    return
  }
  await loadDashboard()
})

function eventColor(type: string) {
  if (type === 'check_in')
    return 'success'
  if (type === 'check_out')
    return 'warning'

  return 'info'
}

function eventIcon(type: string) {
  if (type === 'check_in')
    return 'ri-login-circle-line'
  if (type === 'check_out')
    return 'ri-logout-circle-line'

  return 'ri-edit-line'
}

function eventTypeLabel(type: string) {
  if (type === 'check_in')
    return 'Check In'
  if (type === 'check_out')
    return 'Check Out'
  if (type === 'manual_correction')
    return 'Manual'

  return type.replaceAll('_', ' ')
}

function typeLabel(type: string) {
  if (type === 'staff')
    return 'Staff'
  if (type === 'student')
    return t('Student')

  return type
}

async function openAutoCheckoutDialog() {
  autoCheckoutDialog.value = true
  autoCheckoutDialogError.value = ''
  autoCheckoutCandidatesLoading.value = true
  autoCheckoutCandidates.value = []
  autoCheckoutSelectedIds.value = []
  locationCloseById.value = {}
  try {
    const [units, locations] = await Promise.all([
      listAllUnits({ is_active: true, attendance_status: 'checked_in' }),
      listLocations({ is_active: true, page_size: 200 }),
    ])

    const closeMap: Record<string, string | null> = {}
    for (const loc of locations)
      closeMap[loc.id] = parseCloseFromBusinessHours(loc.business_hours)
    locationCloseById.value = closeMap

    autoCheckoutCandidates.value = units

    // Default-select overnight missed + past-closing; leave in-hours people unchecked.
    autoCheckoutSelectedIds.value = onSiteReadonly.value
      ? []
      : units.filter(shouldDefaultSelect).map(u => u.id)
  }
  catch (e: unknown) {
    autoCheckoutDialogError.value = formatApiError(e, 'Failed to load checked-in units')
  }
  finally {
    autoCheckoutCandidatesLoading.value = false
  }
}

async function confirmAutoCheckout() {
  if (!autoCheckoutEnabled.value || autoCheckoutSelectedIds.value.length === 0)
    return

  autoCheckoutLoading.value = true
  autoCheckoutResult.value = ''
  try {
    const result = await triggerAutoCheckout({ unitIds: [...autoCheckoutSelectedIds.value] })

    autoCheckoutResult.value = result.message
    autoCheckoutDialog.value = false
    await loadDashboard(true)
  }
  catch (e: unknown) {
    autoCheckoutDialogError.value = formatApiError(e, 'Auto-checkout failed')
  }
  finally {
    autoCheckoutLoading.value = false
  }
}
</script>

<template>
  <VContainer>
    <VRow
      class="mb-3"
      align="center"
    >
      <VCol
        cols="12"
        sm="7"
      >
        <h1 class="text-h5 font-weight-bold d-flex align-center gap-2">
          <VIcon
            icon="ri-dashboard-line"
            color="primary"
          />
          Today's Overview
        </h1>
        <p class="text-subtitle-2 text-medium-emphasis mb-0">
          {{ pageSubtitle }}
        </p>
      </VCol>
      <VCol
        cols="12"
        sm="5"
        class="d-flex flex-wrap justify-sm-end gap-2"
      >
        <VBtn
          variant="tonal"
          color="primary"
          prepend-icon="ri-refresh-line"
          :loading="refreshing"
          :disabled="loading"
          @click="loadDashboard(true)"
        >
          Refresh
        </VBtn>
        <VBtn
          v-if="authStore.isAdmin"
          variant="outlined"
          color="warning"
          prepend-icon="ri-time-line"
          :loading="autoCheckoutLoading"
          :disabled="!autoCheckoutEnabled"
          :title="autoCheckoutEnabled
            ? 'Day-end tool: closes open check-ins at 23:59. Do not use while staff are still working.'
            : 'Auto-checkout is disabled. Use Manual correction on Log or Units instead.'"
          @click="openAutoCheckoutDialog"
        >
          Day-end checkout
        </VBtn>
        <VBtn
          variant="outlined"
          :to="{ name: 'attendance-log' }"
          prepend-icon="ri-list-check"
        >
          Full Log
        </VBtn>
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
          @click="loadDashboard(true)"
        >
          Retry
        </VBtn>
      </template>
    </VAlert>

    <VProgressLinear
      v-if="loading && !refreshing"
      indeterminate
      color="primary"
      class="mb-4"
    />

    <template v-else>
      <VAlert
        v-if="autoCheckoutResult"
        type="info"
        variant="tonal"
        density="compact"
        class="mb-3"
        closable
        prepend-icon="ri-checkbox-circle-line"
        @click:close="autoCheckoutResult = ''"
      >
        {{ autoCheckoutResult }}
      </VAlert>

      <div class="text-subtitle-2 font-weight-medium mb-2 d-flex align-center gap-2">
        <VIcon
          icon="ri-pulse-line"
          size="18"
          color="primary"
        />
        Live status
      </div>
      <StatCards :cards="presentStatCards" />

      <div class="text-subtitle-2 font-weight-medium mb-2 d-flex align-center gap-2">
        <VIcon
          icon="ri-bar-chart-box-line"
          size="18"
          color="primary"
        />
        Today at a glance
      </div>
      <StatCards :cards="summaryStatCards" />

      <VAlert
        v-if="stillCheckedInCount > 0 && authStore.isAdmin"
        type="warning"
        variant="tonal"
        class="mb-4"
        prominent
      >
        <template #prepend>
          <VIcon icon="ri-map-pin-user-line" />
        </template>
        <div class="d-flex flex-wrap align-center justify-space-between gap-2 w-100">
          <div>
            <div class="font-weight-medium">
              {{ stillCheckedInCount }} currently on site
            </div>
            <div class="text-body-2">
              Open the list to see each person's {{ t('Location') }} and where they last checked in.
            </div>
          </div>
          <VBtn
            size="small"
            variant="flat"
            color="warning"
            prepend-icon="ri-map-pin-user-line"
            :loading="autoCheckoutCandidatesLoading"
            title="See who is still marked on site"
            @click="openAutoCheckoutDialog"
          >
            Review list
          </VBtn>
        </div>
      </VAlert>

      <VCard
        v-if="authStore.isAdmin"
        class="mb-4 pa-3"
        variant="outlined"
      >
        <div class="text-caption text-medium-emphasis mb-2 d-flex align-center gap-1">
          <VIcon
            icon="ri-flashlight-line"
            size="16"
          />
          Quick links
        </div>
        <div class="d-flex flex-wrap gap-2">
          <VBtn
            size="small"
            variant="tonal"
            color="primary"
            prepend-icon="ri-qr-scan-2-line"
            :to="{ name: 'attendance-scanner' }"
          >
            Scanner
          </VBtn>
          <VBtn
            size="small"
            variant="tonal"
            prepend-icon="ri-calendar-check-line"
            :to="{ name: 'attendance-summaries' }"
          >
            Summaries
          </VBtn>
          <VBtn
            size="small"
            variant="tonal"
            prepend-icon="ri-wallet-3-line"
            :to="{ name: 'attendance-payroll' }"
          >
            Payroll
          </VBtn>
          <VBtn
            size="small"
            variant="tonal"
            prepend-icon="ri-map-pin-line"
            :to="{ name: 'attendance-locations' }"
          >
            Locations
          </VBtn>
        </div>
      </VCard>

      <VCard>
        <VCardTitle class="d-flex align-center justify-space-between flex-wrap gap-2">
          <span class="d-flex align-center gap-2">
            <VIcon
              icon="ri-history-line"
              size="20"
            />
            Recent Activity Today
          </span>
          <span
            v-if="recentEventsCaption"
            class="text-caption text-medium-emphasis"
          >
            {{ recentEventsCaption }}
          </span>
        </VCardTitle>
        <div class="dashboard-table-scroll">
          <VTable
            class="dashboard-table"
            density="compact"
          >
            <thead>
              <tr>
                <th>
                  <span class="d-inline-flex align-center gap-1">
                    <VIcon
                      icon="ri-time-line"
                      size="14"
                    />
                    Time
                  </span>
                </th>
                <th>
                  <span class="d-inline-flex align-center gap-1">
                    <VIcon
                      icon="ri-user-line"
                      size="14"
                    />
                    Unit
                  </span>
                </th>
                <th>
                  <span class="d-inline-flex align-center gap-1">
                    <VIcon
                      icon="ri-price-tag-3-line"
                      size="14"
                    />
                    Type
                  </span>
                </th>
                <th>
                  <span class="d-inline-flex align-center gap-1">
                    <VIcon
                      icon="ri-swap-line"
                      size="14"
                    />
                    Event
                  </span>
                </th>
                <th>
                  <span class="d-inline-flex align-center gap-1">
                    <VIcon
                      icon="ri-map-pin-line"
                      size="14"
                    />
                    Location
                  </span>
                </th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="evt in recentEvents"
                :key="evt.id"
              >
                <td class="text-no-wrap">
                  {{ formatAttendanceTime(evt.recorded_at) }}
                </td>
                <td>{{ evt.unit_name || evt.unit_code || evt.unit_id }}</td>
                <td>
                  <VChip
                    v-if="evt.unit_type"
                    :color="evt.unit_type === 'staff' ? 'info' : 'success'"
                    size="x-small"
                    label
                    :prepend-icon="evt.unit_type === 'staff' ? 'ri-user-line' : 'ri-graduation-cap-line'"
                  >
                    {{ typeLabel(evt.unit_type) }}
                  </VChip>
                  <span v-else>—</span>
                </td>
                <td>
                  <VChip
                    :color="eventColor(evt.event_type)"
                    size="small"
                    label
                    :prepend-icon="eventIcon(evt.event_type)"
                  >
                    {{ eventTypeLabel(evt.event_type) }}
                  </VChip>
                </td>
                <td>
                  <span class="d-inline-flex align-center gap-1">
                    <VIcon
                      v-if="evt.location"
                      icon="ri-map-pin-2-line"
                      size="14"
                      class="text-medium-emphasis"
                    />
                    {{ evt.location || '—' }}
                  </span>
                </td>
              </tr>
              <tr v-if="recentEvents.length === 0">
                <td
                  colspan="5"
                  class="text-center text-medium-emphasis py-8"
                >
                  <VIcon
                    icon="ri-inbox-line"
                    size="28"
                    class="mb-2 d-block mx-auto text-disabled"
                  />
                  No events today
                </td>
              </tr>
            </tbody>
          </VTable>
        </div>
      </VCard>
    </template>

    <AttendanceFormDialog
      v-model="autoCheckoutDialog"
      :title="onSiteDialogTitle"
      :icon="onSiteReadonly ? 'ri-map-pin-user-line' : 'ri-time-line'"
      :max-width="640"
      :saving="autoCheckoutLoading"
      :error="autoCheckoutDialogError"
      :save-label="autoCheckoutSaveLabel"
      :hide-save="onSiteReadonly"
      :cancel-label="onSiteReadonly ? 'Close' : 'Cancel'"
      :form-defaults="false"
      @save="confirmAutoCheckout"
      @cancel="autoCheckoutDialog = false"
      @clear-error="autoCheckoutDialogError = ''"
    >
      <div
        v-if="autoCheckoutCandidatesLoading"
        class="text-center py-6"
      >
        <VProgressCircular
          indeterminate
          color="primary"
        />
      </div>

      <div
        v-else-if="autoCheckoutCandidates.length === 0"
        class="text-center text-medium-emphasis py-6"
      >
        <VIcon
          icon="ri-checkbox-circle-line"
          size="28"
          color="success"
          class="mb-2 d-block mx-auto"
        />
        Nobody is currently on site.
      </div>

      <template v-else>
        <div class="d-flex align-center justify-space-between mb-2">
          <VBtn
            v-if="!onSiteReadonly"
            variant="text"
            size="small"
            @click="toggleSelectAllCandidates"
          >
            {{ allCandidatesSelected ? 'Deselect all' : 'Select all' }}
          </VBtn>
          <span class="text-caption text-medium-emphasis">
            <template v-if="onSiteReadonly">
              {{ autoCheckoutCandidates.length }} on site
            </template>
            <template v-else>
              {{ autoCheckoutSelectedIds.length }} / {{ autoCheckoutCandidates.length }} selected
            </template>
          </span>
        </div>

        <div class="on-site-list">
          <div
            v-for="unit in autoCheckoutCandidates"
            :key="unit.id"
            class="on-site-person"
          >
            <VCheckbox
              v-if="!onSiteReadonly"
              v-model="autoCheckoutSelectedIds"
              :value="unit.id"
              hide-details
              density="compact"
              class="on-site-check"
            />
            <div class="on-site-body">
              <div class="d-flex flex-wrap align-center justify-space-between gap-2">
                <div class="on-site-who">
                  <div class="text-body-1 font-weight-medium">
                    {{ unit.full_name }}
                  </div>
                  <div class="text-caption text-medium-emphasis">
                    {{ unit.code }}
                    · {{ typeLabel(unit.unit_type) }}
                  </div>
                </div>
                <VChip
                  v-if="onSiteKind(unit) === 'on_site_today'"
                  color="success"
                  size="small"
                  label
                  prepend-icon="ri-map-pin-user-line"
                >
                  On site today
                </VChip>
                <VChip
                  v-else-if="onSiteKind(unit) === 'past_closing'"
                  color="warning"
                  size="small"
                  label
                  prepend-icon="ri-time-line"
                >
                  Past closing
                </VChip>
                <VChip
                  v-else
                  color="error"
                  size="small"
                  label
                  prepend-icon="ri-error-warning-line"
                >
                  Possible missed checkout
                </VChip>
              </div>
              <dl class="on-site-facts">
                <div v-if="teamName(unit)">
                  <dt>{{ t('Location') }}</dt>
                  <dd>{{ teamName(unit) }}</dd>
                </div>
                <div>
                  <dt>Last check-in</dt>
                  <dd>{{ unit.last_event_location || '—' }}</dd>
                </div>
                <div>
                  <dt>When</dt>
                  <dd>{{ onSiteWhen(unit) || '—' }}</dd>
                </div>
              </dl>
            </div>
          </div>
        </div>
      </template>
      <p
        v-if="onSiteReadonly"
        class="text-caption text-medium-emphasis mt-3 mb-0"
      >
        Day-end checkout is off. Record the real check-out with Manual correction on the
        <RouterLink :to="{ name: 'attendance-log' }">
          Log
        </RouterLink>.
      </p>
      <p
        v-else-if="autoCheckoutCandidates.length > 0"
        class="text-caption text-medium-emphasis mt-3 mb-0"
      >
        Unselected people stay on site. Closing writes a 23:59 check-out.
      </p>
    </AttendanceFormDialog>
  </VContainer>
</template>

<style scoped lang="scss">
.dashboard-table-scroll {
  overflow-x: auto;
}

.dashboard-table :deep(thead th),
.dashboard-table :deep(tbody td) {
  vertical-align: middle;
}

.on-site-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-height: min(60vh, 520px);
  overflow: auto;
}

.on-site-person {
  display: flex;
  align-items: flex-start;
  gap: 4px;
  padding: 12px;
  border: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
  border-radius: 8px;
}

.on-site-check {
  flex: 0 0 auto;
  margin-top: -2px;
}

.on-site-body {
  flex: 1 1 auto;
  min-width: 0;
}

.on-site-who {
  min-width: 0;
  overflow-wrap: anywhere;
}

.on-site-facts {
  display: grid;
  gap: 6px;
  margin: 10px 0 0;
}

.on-site-facts > div {
  display: grid;
  grid-template-columns: 7.5rem minmax(0, 1fr);
  gap: 8px;
  align-items: start;
}

.on-site-facts dt {
  color: rgba(var(--v-theme-on-surface), 0.6);
  font-size: 0.75rem;
  line-height: 1.4;
}

.on-site-facts dd {
  margin: 0;
  font-size: 0.875rem;
  line-height: 1.4;
  overflow-wrap: anywhere;
  white-space: normal;
}
</style>
