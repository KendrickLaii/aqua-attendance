<script setup lang="ts">
import type { Shift, ShiftTemplate } from '@/api/attendance/shifts'
import { loadBranding, useBranding } from '@/composables/useBranding'
import { loadFeatureFlags, useFeatureFlags } from '@/composables/useFeatureFlags'
import ShiftTemplatePicker from '@/components/attendance/shifts/ShiftTemplatePicker.vue'
import ShiftTimeField from '@/components/attendance/shifts/ShiftTimeField.vue'
import ShiftWeekGrid from '@/components/attendance/shifts/ShiftWeekGrid.vue'
import {
  type StaffClient,
  type StaffLocation,
  type StaffShiftMe,
  type StaffShiftRequest,
  cancelStaffShiftRequest,
  createStaffShiftRequest,
  fetchStaffClients,
  fetchStaffLocations,
  fetchStaffMe,
  fetchStaffTeamWeek,
  fetchStaffTemplates,
  fetchStaffWeek,
  loginStaffShift,
  logoutStaffShift,
  useStaffShiftToken,
} from '@/api/attendance/staffShifts'
import { formatApiError } from '@/utils/formatApiDetail'
import {
  STAFF_EMPLOYEE_ID_LOGIN_HINT,
  STAFF_SHIFT_LOGIN_HINT,
  STAFF_SHIFT_REJECTED_HINT,
  STAFF_SHIFT_REQUEST_DAY_HINT,
  STAFF_SHIFT_REQUEST_DIALOG_HINT,
  STAFF_SHIFT_WEEK_HINT,
} from '@/utils/shiftStaffCopy'
import {
  addDays,
  formatDayHeader,
  formatWeekRange,
  groupShiftsByCell,
  hhmm,
  isWeekend,
  mondayOf,
  normalizeHhmm,
  overlappingShiftIds,
  readableTextColor,
  toIsoDate,
  weekDates,
} from '@/utils/shiftDisplay'

definePage({
  meta: {
    public: true,
    layout: 'blank',
  },
})

const token = useStaffShiftToken()
const route = useRoute()
const router = useRouter()
const { brand } = useBranding()
const { featureFlags } = useFeatureFlags()
const usesEmployeeId = computed(() => brand.value.key === 'cpa')
const hasJobNav = computed(() => usesEmployeeId.value && featureFlags.value.jobManagement)

const brandReady = ref(false)

loadBranding().finally(() => {
  brandReady.value = true
})
loadFeatureFlags()

const jobViews = [
  { view: 'guide', title: 'Policy Guide', icon: 'ri-compass-3-line', page: defineAsyncComponent(() => import('@/pages/attendance/job-management/guide.vue')) },
  { view: 'timesheet', title: 'Daily Timesheet', icon: 'ri-calendar-check-line', page: defineAsyncComponent(() => import('@/pages/attendance/job-management/my-timesheet.vue')) },
  { view: 'dashboard', title: 'Summary Dashboard', icon: 'ri-bar-chart-box-line', page: defineAsyncComponent(() => import('@/pages/attendance/job-management/dashboard.vue')) },
]

const jobView = computed(() => (hasJobNav.value ? jobViews.find(v => v.view === route.query.view) : undefined))

function openView(view?: string) {
  router.push({ query: view ? { view } : {} })
}

const me = ref<StaffShiftMe | null>(null)
const loginForm = reactive({ code: '', pin: '' })
const showPin = ref(false)
const loginError = ref('')
const loginBusy = ref(false)

const weekStart = ref(mondayOf(new Date()))
const today = toIsoDate(new Date())
const dates = computed(() => weekDates(weekStart.value))
const shifts = ref<Shift[]>([])
const teamStaff = ref<{ id: string; code: string; full_name: string; is_active: boolean }[]>([])
const teamShifts = ref<Shift[]>([])
const requests = ref<StaffShiftRequest[]>([])
const templates = ref<ShiftTemplate[]>([])
const locations = ref<StaffLocation[]>([])
const loadError = ref('')
const pageBusy = ref(false)

const requestOpen = ref(false)
const requestDate = ref('')
const requestBusy = ref(false)
const requestError = ref('')

const requestForm = reactive({
  location_id: '',
  template_id: '' as string,
  start_time: '09:00',
  end_time: '13:00',
  title: '',
  color: '#1565C0',
  notes: '',
  client_unit_id: null as string | null,
})

const clients = ref<StaffClient[]>([])
const clientQuery = ref('')
const clientsBusy = ref(false)
let clientSearchTimer: ReturnType<typeof setTimeout> | undefined

const clientItems = computed(() =>
  clients.value.map(client => ({
    value: client.id,
    title: `${client.code} · ${client.full_name}`,
  })),
)

function clientLabel(code: string | null, name: string | null) {
  return [code, name].filter(Boolean).join(' · ')
}

function locationOf(id: string) {
  return locations.value.find(l => l.id === id)
}

function locationShort(id: string) {
  const loc = locationOf(id)

  return loc?.name_en || loc?.name_zh || ''
}

function locationFull(id: string) {
  const loc = locationOf(id)

  return loc ? [loc.name_en, loc.name_zh].filter(Boolean).join(' · ') : ''
}

const pendingCount = computed(() => requests.value.filter(r => r.status === 'pending').length)

const teamShiftsByCell = computed(() => groupShiftsByCell(teamShifts.value))
const teamOverlapIds = computed(() => overlappingShiftIds(teamShifts.value))
const teamLocationById = computed(() => new Map(locations.value.map(location => [location.id, location])))
const teamSearch = ref('')

const visibleTeamStaff = computed(() => {
  const query = teamSearch.value.trim().toLowerCase()
  if (!query)
    return teamStaff.value

  return teamStaff.value.filter(person =>
    [person.full_name, person.code].some(value => value.toLowerCase().includes(query)),
  )
})

function itemsOn(date: string) {
  return {
    shifts: shifts.value.filter(s => s.shift_date === date),
    pending: requests.value.filter(r => r.shift_date === date && r.status === 'pending'),
    rejected: requests.value.filter(r => r.shift_date === date && r.status === 'rejected'),
  }
}

async function loadWeek() {
  pageBusy.value = true
  loadError.value = ''
  try {
    const [week, templateList, locationList, team] = await Promise.all([
      fetchStaffWeek(weekStart.value, addDays(weekStart.value, 6)),
      fetchStaffTemplates(),
      fetchStaffLocations(),
      fetchStaffTeamWeek(weekStart.value, addDays(weekStart.value, 6)),
    ])

    shifts.value = week.shifts
    teamStaff.value = team.staff
    teamShifts.value = team.shifts
    requests.value = week.requests
    templates.value = templateList
    locations.value = locationList
  }
  catch (e) {
    loadError.value = formatApiError(e, 'Could not load your shifts.')

    const status = e && typeof e === 'object' && 'statusCode' in e ? (e as { statusCode?: number }).statusCode : undefined
    if (status === 401) {
      token.value = null
      me.value = null
    }
  }
  finally {
    pageBusy.value = false
  }
}

async function restoreSession() {
  if (!token.value)
    return
  try {
    me.value = await fetchStaffMe()
    await loadWeek()
  }
  catch {
    token.value = null
    me.value = null
  }
}

onMounted(restoreSession)

async function handleLogin() {
  loginBusy.value = true
  loginError.value = ''
  try {
    await Promise.all([loadBranding(), loadFeatureFlags()])
    me.value = await loginStaffShift(loginForm.code.trim(), loginForm.pin.trim())
    await loadWeek()
  }
  catch (e) {
    const message = formatApiError(e, `Login failed. Check your ${usesEmployeeId.value ? 'Employee ID' : 'staff code'} and PIN.`)

    loginError.value = message === 'Account disabled' || message === 'Staff record is inactive'
      ? 'This staff record is inactive. Ask the office.'
      : message
  }
  finally {
    loginBusy.value = false
  }
}

async function handleLogout() {
  await logoutStaffShift()
  me.value = null
  loginForm.pin = ''
  if (route.query.view)
    router.replace({ query: {} })
  shifts.value = []
  teamStaff.value = []
  teamShifts.value = []
  requests.value = []
}

function openRequest(date: string) {
  requestDate.value = date
  requestError.value = ''
  requestForm.location_id = locations.value[0]?.id ?? ''

  const template = templates.value[0]

  requestForm.template_id = template?.id ?? ''
  requestForm.start_time = template ? hhmm(template.start_time) : '09:00'
  requestForm.end_time = template ? hhmm(template.end_time) : '13:00'
  requestForm.title = template?.name ?? ''
  requestForm.color = template?.color ?? '#1565C0'
  requestForm.notes = ''
  requestForm.client_unit_id = null
  clientQuery.value = ''
  clients.value = []
  requestOpen.value = true
  loadClients('').catch(() => undefined)
}

async function loadClients(query: string) {
  if (!requestForm.location_id) {
    clients.value = []

    return
  }
  clientsBusy.value = true
  try {
    const rows = await fetchStaffClients(requestForm.location_id, query.trim())
    const selected = clients.value.find(client => client.id === requestForm.client_unit_id)

    clients.value = selected && !rows.some(client => client.id === selected.id) ? [selected, ...rows] : rows
  }
  catch {
    clients.value = []
  }
  finally {
    clientsBusy.value = false
  }
}

function onClientSearch(value: string) {
  clientQuery.value = value
  if (clientSearchTimer)
    clearTimeout(clientSearchTimer)
  clientSearchTimer = setTimeout(() => {
    loadClients(value).catch(() => undefined)
  }, 250)
}

function onLocationChange() {
  requestForm.client_unit_id = null
  clientQuery.value = ''
  loadClients('').catch(() => undefined)
}

function applyTemplate(template: ShiftTemplate) {
  requestForm.template_id = template.id
  requestForm.start_time = hhmm(template.start_time)
  requestForm.end_time = hhmm(template.end_time)
  requestForm.title = template.name
  requestForm.color = template.color
}

async function submitRequest() {
  requestError.value = ''

  const typed = clientQuery.value.trim()
  const picked = clientItems.value.find(item => item.value === requestForm.client_unit_id)
  if (typed && (!picked || picked.title !== typed)) {
    requestError.value = 'Choose a client from the list.'

    return
  }
  const start = normalizeHhmm(requestForm.start_time)
  const end = normalizeHhmm(requestForm.end_time)
  if (!start || !end) {
    requestError.value = 'Use HH:mm, for example 18:00.'

    return
  }
  requestForm.start_time = start
  requestForm.end_time = end
  requestBusy.value = true
  try {
    await createStaffShiftRequest({
      location_id: requestForm.location_id,
      shift_date: requestDate.value,
      start_time: start,
      end_time: end,
      title: requestForm.title || null,
      color: requestForm.color,
      notes: requestForm.notes.trim() || null,
      template_id: requestForm.template_id || null,
      client_unit_id: requestForm.client_unit_id,
    })
    requestOpen.value = false
    await loadWeek()
  }
  catch (e) {
    requestError.value = formatApiError(e, 'Could not submit this shift.')
  }
  finally {
    requestBusy.value = false
  }
}

async function cancelRequest(id: string) {
  pageBusy.value = true
  try {
    await cancelStaffShiftRequest(id)
    await loadWeek()
  }
  catch (e) {
    loadError.value = formatApiError(e, 'Could not cancel this request.')
  }
  finally {
    pageBusy.value = false
  }
}
</script>

<template>
  <div
    class="d-flex justify-center pa-4"
    :class="{ 'portal-shell': me && hasJobNav }"
    style="min-height: 100vh; background: rgb(var(--v-theme-background))"
  >
    <nav
      v-if="me && hasJobNav"
      class="portal-nav"
      aria-label="Staff navigation"
    >
      <VBtn
        class="portal-nav-main"
        prepend-icon="ri-timer-line"
        :variant="jobView ? 'flat' : 'tonal'"
        :color="jobView ? 'primary' : undefined"
        :aria-current="jobView ? 'true' : undefined"
        @click="jobView || openView('timesheet')"
      >
        Job Management
      </VBtn>
      <div
        v-if="jobView && me.has_timesheet_access"
        class="portal-subnav"
      >
        <VBtn
          v-for="item in jobViews"
          :key="item.view"
          size="small"
          :prepend-icon="item.icon"
          :variant="item.view === jobView.view ? 'tonal' : 'text'"
          :color="item.view === jobView.view ? 'primary' : undefined"
          :aria-current="item.view === jobView.view ? 'page' : undefined"
          @click="openView(item.view)"
        >
          {{ item.title }}
        </VBtn>
      </div>
      <VBtn
        class="portal-nav-main"
        prepend-icon="ri-calendar-schedule-line"
        :variant="jobView ? 'tonal' : 'flat'"
        :color="jobView ? undefined : 'primary'"
        :aria-current="jobView ? undefined : 'page'"
        @click="openView(undefined)"
      >
        Shift
      </VBtn>
    </nav>

    <div
      class="portal-body"
      :style="{ maxWidth: jobView ? '1400px' : '1180px' }"
    >
      <div
        v-if="!me && brandReady"
        class="d-flex align-center justify-center"
        style="min-height: calc(100vh - 32px)"
      >
        <VCard
          class="pa-6"
          max-width="440"
          width="100%"
        >
          <VCardTitle class="text-h5 text-center mb-2">
            <VIcon
              icon="ri-calendar-schedule-line"
              class="me-2"
            />
            Staff sign in
          </VCardTitle>
          <VCardSubtitle class="text-center mb-1">
            Sign in with your {{ usesEmployeeId ? 'Employee ID' : 'staff code' }} and PIN
          </VCardSubtitle>
          <p class="text-caption text-medium-emphasis text-center mb-4">
            {{ usesEmployeeId ? STAFF_EMPLOYEE_ID_LOGIN_HINT : STAFF_SHIFT_LOGIN_HINT }}
          </p>
          <VAlert
            v-if="loginError"
            type="error"
            variant="tonal"
            class="mb-4"
            closable
            @click:close="loginError = ''"
          >
            {{ loginError }}
          </VAlert>
          <VForm @submit.prevent="handleLogin">
            <VTextField
              v-model="loginForm.code"
              :label="usesEmployeeId ? 'Employee ID' : 'Staff code'"
              prepend-inner-icon="ri-user-line"
              autocomplete="username"
              class="mb-3"
            />
            <VTextField
              v-model="loginForm.pin"
              label="PIN"
              :type="showPin ? 'text' : 'password'"
              prepend-inner-icon="ri-lock-line"
              inputmode="numeric"
              maxlength="6"
              autocomplete="current-password"
              class="mb-4"
            >
              <template #append-inner>
                <VIcon
                  :icon="showPin ? 'ri-eye-off-line' : 'ri-eye-line'"
                  style="cursor: pointer"
                  @click="showPin = !showPin"
                />
              </template>
            </VTextField>
            <VBtn
              type="submit"
              block
              color="primary"
              size="large"
              :loading="loginBusy"
            >
              Sign in
            </VBtn>
            <VBtn
              block
              variant="text"
              class="mt-2"
              prepend-icon="ri-arrow-left-line"
              :to="{ name: 'attendance-login' }"
            >
              Office sign in
            </VBtn>
          </VForm>
        </VCard>
      </div>

      <template v-else-if="me">
        <div class="d-flex flex-wrap align-center gap-3 mb-4">
          <div class="me-auto">
            <div class="text-h5 font-weight-medium">
              {{ me.full_name }}
            </div>
            <div
              v-if="jobView"
              class="text-body-2 text-medium-emphasis"
            >
              {{ me.employee_id || me.code }}
            </div>
            <div
              v-else
              class="text-body-2 text-medium-emphasis"
            >
              {{ (usesEmployeeId && me.employee_id) || me.code }} · {{ shifts.length }} confirmed · {{ pendingCount }} pending
            </div>
            <div
              v-if="!jobView"
              class="text-caption text-medium-emphasis"
            >
              {{ STAFF_SHIFT_WEEK_HINT }}
            </div>
          </div>
          <VBtn
            variant="text"
            @click="handleLogout"
          >
            Sign out
          </VBtn>
        </div>

        <template v-if="jobView">
          <div
            v-if="me.has_timesheet_access"
            class="portal-page"
          >
            <component
              :is="jobView.page"
              :key="jobView.view"
            />
          </div>
          <VAlert
            v-else
            type="info"
            variant="tonal"
          >
            Timesheets are not set up for you yet. Ask an admin to link a login account to your staff record.
          </VAlert>
        </template>

        <template v-else>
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

          <VCard>
            <div class="d-flex flex-wrap align-center gap-2 pa-3">
              <IconBtn
                aria-label="Previous week"
                @click="weekStart = addDays(weekStart, -7); loadWeek()"
              >
                <VIcon icon="ri-arrow-left-s-line" />
              </IconBtn>
              <div class="text-h6">
                {{ formatWeekRange(weekStart) }}
              </div>
              <IconBtn
                aria-label="Next week"
                @click="weekStart = addDays(weekStart, 7); loadWeek()"
              >
                <VIcon icon="ri-arrow-right-s-line" />
              </IconBtn>
              <VSpacer />
              <span class="text-caption text-medium-emphasis">
                <span class="legend-dot legend-dot-solid" />Confirmed
                <span class="text-medium-emphasis ms-1">已確認</span>
                <span class="legend-dot legend-dot-wait ms-3" />Pending
                <span class="text-medium-emphasis ms-1">待確認</span>
              </span>
              <VProgressCircular
                v-if="pageBusy"
                indeterminate
                size="20"
                width="2"
              />
            </div>
            <div class="week">
              <section
                v-for="date in dates"
                :key="date"
                class="day"
                :class="{ today: date === today, weekend: isWeekend(date) }"
              >
                <header class="day-head">
                  <span>{{ formatDayHeader(date).weekday }}</span>
                  <strong>{{ formatDayHeader(date).day }}</strong>
                  <VChip
                    v-if="date === today"
                    size="x-small"
                    color="primary"
                    variant="tonal"
                  >
                    Today
                  </VChip>
                </header>

                <div
                  v-for="shift in itemsOn(date).shifts"
                  :key="shift.id"
                  class="shift-block"
                  :style="{ '--shift-bg': shift.color, 'color': readableTextColor(shift.color) }"
                >
                  <span class="shift-time">{{ hhmm(shift.start_time) }}–{{ hhmm(shift.end_time) }}</span>
                  <span
                    v-if="shift.title"
                    class="shift-title"
                  >{{ shift.title }}</span>
                  <span
                    v-if="clientLabel(shift.client_code ?? null, shift.client_name ?? null)"
                    class="shift-sub"
                  >{{ clientLabel(shift.client_code ?? null, shift.client_name ?? null) }}</span>
                  <span
                    v-if="shift.notes"
                    class="shift-notes"
                  >{{ shift.notes }}</span>
                  <span
                    class="shift-sub"
                    :title="locationFull(shift.location_id)"
                  >{{ locationShort(shift.location_id) }}</span>
                </div>

                <div
                  v-for="request in itemsOn(date).pending"
                  :key="request.id"
                  class="shift-block shift-pending"
                  :style="{ '--shift-bg': request.color }"
                >
                  <span class="shift-time">{{ hhmm(request.start_time) }}–{{ hhmm(request.end_time) }}</span>
                  <span
                    v-if="request.title"
                    class="shift-title"
                  >{{ request.title }}</span>
                  <span
                    v-if="clientLabel(request.client_code, request.client_name)"
                    class="shift-sub"
                  >{{ clientLabel(request.client_code, request.client_name) }}</span>
                  <span
                    class="shift-sub"
                    :title="locationFull(request.location_id)"
                  >{{ locationShort(request.location_id) }}</span>
                  <span
                    v-if="request.notes"
                    class="shift-notes"
                  >{{ request.notes }}</span>
                  <span class="shift-sub">Pending</span>
                  <VBtn
                    size="x-small"
                    variant="text"
                    color="error"
                    class="align-self-start px-0"
                    @click="cancelRequest(request.id)"
                  >
                    Cancel
                  </VBtn>
                </div>

                <div
                  v-for="request in itemsOn(date).rejected"
                  :key="request.id"
                  class="rejected"
                >
                  {{ hhmm(request.start_time) }}–{{ hhmm(request.end_time) }} {{ STAFF_SHIFT_REJECTED_HINT }}
                  <template v-if="request.reject_reason">
                    · {{ request.reject_reason }}
                  </template>
                  <div v-if="request.notes">
                    {{ request.notes }}
                  </div>
                  <VBtn
                    size="x-small"
                    variant="text"
                    color="error"
                    class="px-0"
                    @click="cancelRequest(request.id)"
                  >
                    Delete
                  </VBtn>
                </div>

                <VBtn
                  size="small"
                  variant="text"
                  class="mt-auto"
                  prepend-icon="ri-add-line"
                  @click="openRequest(date)"
                >
                  Request
                  <VTooltip
                    activator="parent"
                    location="top"
                  >
                    {{ STAFF_SHIFT_REQUEST_DAY_HINT }}
                  </VTooltip>
                </VBtn>
              </section>
            </div>
          </VCard>

          <section class="team-schedule">
            <div class="d-flex flex-wrap align-center gap-3 mb-2">
              <div class="text-h6">
                Shift Schedule
              </div>
              <VTextField
                v-model="teamSearch"
                placeholder="Search staff"
                prepend-inner-icon="ri-search-line"
                density="compact"
                hide-details
                clearable
                class="filter-field"
              />
            </div>
            <VCard>
              <ShiftWeekGrid
                v-if="visibleTeamStaff.length"
                readonly
                :dates="dates"
                :rows="visibleTeamStaff"
                :shifts-by-cell="teamShiftsByCell"
                :overlap-ids="teamOverlapIds"
                :location-by-id="teamLocationById"
                show-location
                show-notes
                :today="today"
              />
              <div
                v-else
                class="text-medium-emphasis pa-6"
              >
                {{ teamSearch.trim() ? 'No staff match your search.' : 'No staff on your team.' }}
              </div>
            </VCard>
          </section>
        </template>
      </template>
    </div>

    <VDialog
      v-model="requestOpen"
      max-width="560"
    >
      <VCard>
        <VCardTitle>
          Request a shift
          <template v-if="requestDate">
            · {{ formatDayHeader(requestDate).weekday }} {{ formatDayHeader(requestDate).day }}
          </template>
        </VCardTitle>
        <VCardSubtitle class="px-4 pb-2">
          {{ STAFF_SHIFT_REQUEST_DIALOG_HINT }}
        </VCardSubtitle>
        <VCardText>
          <VAlert
            v-if="requestError"
            type="error"
            variant="tonal"
            class="mb-3"
          >
            {{ requestError }}
          </VAlert>
          <ShiftTemplatePicker
            v-if="templates.length"
            class="mb-3"
            :templates="templates"
            :selected-id="requestForm.template_id"
            :max-height="220"
            @pick="applyTemplate"
          />
          <VSelect
            v-model="requestForm.location_id"
            :items="locations.map(l => ({ title: locationFull(l.id), value: l.id }))"
            label="Location"
            @update:model-value="onLocationChange"
          />
          <div class="d-flex gap-3 mt-2">
            <ShiftTimeField
              v-model="requestForm.start_time"
              label="Start"
              density="default"
            />
            <ShiftTimeField
              v-model="requestForm.end_time"
              label="End"
              density="default"
            />
          </div>
          <VTextarea
            v-model="requestForm.notes"
            class="mt-2"
            label="Notes"
            rows="2"
            density="comfortable"
          />
        </VCardText>
        <VCardActions class="px-4 pt-0 pb-4">
          <VAutocomplete
            v-model="requestForm.client_unit_id"
            class="client-field"
            density="compact"
            hide-details
            :items="clientItems"
            item-title="title"
            item-value="value"
            label="Client"
            placeholder="Code or name"
            clearable
            no-filter
            :loading="clientsBusy"
            :menu-props="{ maxHeight: 280 }"
            no-data-text="No matching client"
            @update:search="onClientSearch"
          />
          <VSpacer />
          <VBtn
            variant="text"
            @click="requestOpen = false"
          >
            Close
          </VBtn>
          <VBtn
            color="primary"
            :loading="requestBusy"
            :disabled="!requestForm.location_id"
            @click="submitRequest"
          >
            Submit request
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>
  </div>
</template>

<style scoped>
.portal-body {
  width: 100%;
  min-width: 0;
}

.portal-shell {
  gap: 24px;
}

.portal-nav {
  position: sticky;
  top: 16px;
  display: flex;
  flex: 0 0 210px;
  flex-direction: column;
  gap: 8px;
  align-self: flex-start;
}

.portal-nav :deep(.v-btn) {
  justify-content: flex-start;
}

.portal-subnav {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding-inline-start: 8px;
}

.portal-page > :deep(.v-container) {
  max-width: none;
  padding: 0;
}

@media (max-width: 900px) {
  .portal-shell {
    flex-direction: column;
    gap: 16px;
    align-items: center;
  }

  .portal-nav {
    position: static;
    flex: none;
    flex-flow: row wrap;
    align-self: stretch;
  }

  .portal-nav-main {
    flex: 1 1 auto;
    justify-content: center !important;
  }

  .portal-subnav {
    flex: 1 0 100%;
    flex-flow: row wrap;
    order: 1;
    padding: 0;
  }
}

.client-field {
  flex: 1 1 220px;
  min-width: 0;
  max-width: 280px;
}

.week {
  display: grid;
  grid-template-columns: repeat(7, minmax(140px, 1fr));
  gap: 8px;
  overflow-x: auto;
  padding: 0 12px 16px;
}

.day {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-height: 180px;
  padding: 8px;
  border-radius: 8px;
  background: rgba(var(--v-theme-on-surface), 0.03);
}

.day.weekend {
  background: rgba(var(--v-theme-on-surface), 0.018);
}

.day.today {
  background: rgba(var(--v-theme-primary), 0.05);
  box-shadow: inset 0 0 0 1px rgb(var(--v-theme-primary));
}

.day-head {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  align-items: baseline;
  margin-bottom: 2px;
}

.day-head span {
  color: rgba(var(--v-theme-on-surface), 0.55);
  font-size: 0.7rem;
  letter-spacing: 0.06em;
  text-transform: uppercase;
}

.shift-block {
  display: flex;
  flex-direction: column;
  border-radius: 6px;
  background: var(--shift-bg);
  box-shadow: 0 1px 2px rgba(0, 0, 0, 12%);
  line-height: 1.25;
  padding-block: 5px;
  padding-inline: 8px;
}

.shift-time {
  font-size: 0.8rem;
  font-weight: 600;
}

.shift-title,
.shift-sub {
  overflow: hidden;
  font-size: 0.72rem;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.shift-sub {
  opacity: 0.85;
}

.shift-notes {
  font-size: 0.75rem;
  line-height: 1.3;
  white-space: pre-wrap;
}

.shift-pending {
  border: 1px dashed rgba(var(--v-theme-on-surface), 0.28);
  border-left: 3px solid var(--shift-bg);
  background: rgb(var(--v-theme-surface));
  color: rgb(var(--v-theme-on-surface));
}

.rejected {
  margin: 0;
  color: rgb(var(--v-theme-error));
  font-size: 0.72rem;
  line-height: 1.35;
}

.legend-dot {
  display: inline-block;
  border-radius: 3px;
  block-size: 10px;
  inline-size: 10px;
  margin-inline-end: 6px;
  vertical-align: -1px;
}

.legend-dot-solid {
  background: rgb(var(--v-theme-primary));
}

.legend-dot-wait {
  border: 2px solid rgb(var(--v-theme-primary));
}

.team-schedule {
  margin-top: 28px;
}

.filter-field {
  max-inline-size: 240px;
}

@media (max-width: 720px) {
  .week {
    grid-template-columns: 1fr;
  }
}
</style>
