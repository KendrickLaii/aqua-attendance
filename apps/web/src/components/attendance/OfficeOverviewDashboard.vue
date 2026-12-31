<script setup lang="ts">
import { listShiftRequests } from '@/api/attendance/shifts'
import { getTimesheetAccess, getTimesheetReport } from '@/api/attendance/timesheets'
import { useAttendanceAuthStore } from '@/stores/useAttendanceAuthStore'
import { formatApiError } from '@/utils/formatApiDetail'
import { useAutoClearAlerts } from '@/composables/useAutoClearAlert'

const authStore = useAttendanceAuthStore()
const loading = ref(true)
const loadError = ref('')
const pendingRequests = ref(0)
const waitingLines = ref(0)
const canViewTeam = ref(false)

useAutoClearAlerts(loadError)

const cards = computed(() => {
  const items = [
    {
      label: 'Daily Timesheet',
      value: 'Open',
      hint: 'Fill in this week',
      to: { name: 'attendance-job-management-my-timesheet' },
      icon: 'ri-calendar-check-line',
    },
    {
      label: 'Approvals',
      value: String(waitingLines.value),
      hint: 'lines waiting for review',
      to: { name: 'attendance-job-management-review' },
      icon: 'ri-checkbox-multiple-line',
    },
  ]

  if (authStore.isAdmin) {
    items.push({
      label: 'Shifts',
      value: String(pendingRequests.value),
      hint: 'pending staff requests',
      to: { name: 'attendance-shifts' },
      icon: 'ri-calendar-schedule-line',
    })
  }

  if (canViewTeam.value) {
    items.push({
      label: 'All Timesheets',
      value: 'Open',
      hint: 'Team report',
      to: { name: 'attendance-job-management-all-lines' },
      icon: 'ri-file-list-3-line',
    })
  }

  return items
})

async function loadOverview() {
  loading.value = true
  loadError.value = ''
  try {
    const access = await getTimesheetAccess().catch(() => null)

    canViewTeam.value = !!access?.can_view_team

    const report = await getTimesheetReport({
      scope: authStore.isAdmin ? 'team' : 'mine',
      status: 'submitted',
      page: 1,
      page_size: 1,
    }).catch(() => null)

    waitingLines.value = report?.summary.line_count ?? 0

    if (authStore.isAdmin)
      pendingRequests.value = (await listShiftRequests('pending')).length
  }
  catch (e) {
    loadError.value = formatApiError(e, 'Failed to load the overview.')
  }
  finally {
    loading.value = false
  }
}

onMounted(loadOverview)
</script>

<template>
  <VContainer>
    <div class="d-flex flex-wrap align-center justify-space-between gap-3 mb-4">
      <div>
        <h1 class="text-h5 font-weight-bold">
          Today's Overview
        </h1>
        <p class="text-subtitle-2 text-medium-emphasis mb-0">
          Timesheets and shifts
        </p>
      </div>
      <VBtn
        variant="tonal"
        color="primary"
        prepend-icon="ri-refresh-line"
        :loading="loading"
        @click="loadOverview"
      >
        Refresh
      </VBtn>
    </div>

    <VAlert
      v-if="loadError"
      type="error"
      variant="tonal"
      class="mb-4"
    >
      {{ loadError }}
    </VAlert>

    <VProgressLinear
      v-if="loading"
      indeterminate
      class="mb-4"
    />

    <VRow>
      <VCol
        v-for="card in cards"
        :key="card.label"
        cols="12"
        sm="6"
        md="3"
      >
        <VCard
          :to="card.to"
          variant="outlined"
        >
          <VCardText>
            <div class="d-flex align-center gap-2 mb-2">
              <VIcon :icon="card.icon" />
              <span class="text-caption text-medium-emphasis">{{ card.label }}</span>
            </div>
            <div class="text-h5">
              {{ card.value }}
            </div>
            <div class="text-caption text-medium-emphasis">
              {{ card.hint }}
            </div>
          </VCardText>
        </VCard>
      </VCol>
    </VRow>

    <div
      v-if="authStore.isAdmin"
      class="d-flex flex-wrap gap-2 mt-4"
    >
      <VBtn
        variant="tonal"
        :to="{ name: 'attendance-staff' }"
      >
        Staff Management
      </VBtn>
      <VBtn
        variant="tonal"
        :to="{ name: 'attendance-clients' }"
      >
        Client Management
      </VBtn>
      <VBtn
        variant="tonal"
        :to="{ name: 'attendance-users' }"
      >
        User Management
      </VBtn>
    </div>
  </VContainer>
</template>
