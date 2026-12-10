<script setup lang="ts">
import type { JobListItem } from '@/api/attendance/jobLists'
import type { Job } from '@/api/attendance/jobs'
import {
  type TimesheetEntry,
  type TimesheetEntryInput,
  createMyEntry,
  updateMyEntry,
} from '@/api/attendance/timesheets'
import { formatApiError } from '@/utils/formatApiDetail'

const props = defineProps<{
  modelValue: boolean
  editingEntry: TimesheetEntry | null
  defaultDate: string
  lists: JobListItem[]
  jobs: Job[]
}>()

const emit = defineEmits<{
  'update:modelValue': [value: boolean]
  saved: []
}>()

const toast = useToast()
const saving = ref(false)
const saveError = ref('')

const form = reactive({
  work_date: '',
  category_id: '',
  job_id: null as string | null,
  activity_id: null as string | null,
  role_id: null as string | null,
  phase_id: null as string | null,
  work_location_id: null as string | null,
  normal_hours: '',
  ot_hours: '',
  description: '',
})

function options(listKey: JobListItem['list_key']) {
  return props.lists
    .filter(item => item.list_key === listKey && item.is_active)
    .map(item => ({ title: item.code ? `${item.code} · ${item.label}` : item.label, value: item.id }))
}

const categoryOptions = computed(() => options('category'))
const roleOptions = computed(() => options('role'))
const phaseOptions = computed(() => options('phase'))
const locationOptions = computed(() => options('location'))

const category = computed(() => props.lists.find(item => item.id === form.category_id))
const isChargeable = computed(() => !!category.value?.is_chargeable)

const activityOptions = computed(() =>
  props.lists
    .filter(item => item.list_key === 'activity' && item.is_active && item.parent_id === form.category_id)
    .map(item => ({ title: `${item.code} · ${item.label}`, value: item.id })),
)

const jobOptions = computed(() =>
  props.jobs.map(job => ({
    title: `${job.code} · ${job.client?.full_name ?? ''} · ${job.engagement}`,
    value: job.id,
  })),
)

const totalHours = computed(() => (Number(form.normal_hours) || 0) + (Number(form.ot_hours) || 0))

watch(() => form.category_id, (next, prev) => {
  if (prev && next !== prev)
    form.activity_id = null
})

watch(() => props.modelValue, open => {
  if (!open)
    return
  saveError.value = ''

  const e = props.editingEntry

  Object.assign(form, {
    work_date: e?.work_date ?? props.defaultDate,
    category_id: e?.category_id ?? '',
    job_id: e?.job_id ?? null,
    activity_id: e?.activity_id ?? null,
    role_id: e?.role_id ?? null,
    phase_id: e?.phase_id ?? null,
    work_location_id: e?.work_location_id ?? null,
    normal_hours: e ? String(e.normal_hours) : '',
    ot_hours: e && e.ot_hours ? String(e.ot_hours) : '',
    description: e?.description ?? '',
  })
})

async function save() {
  if (!form.work_date || !form.category_id) {
    saveError.value = 'Pick the work date and time category.'

    return
  }
  saving.value = true
  saveError.value = ''

  const payload: TimesheetEntryInput = {
    work_date: form.work_date,
    category_id: form.category_id,
    job_id: isChargeable.value ? form.job_id : null,
    activity_id: isChargeable.value ? null : form.activity_id,
    role_id: form.role_id,
    phase_id: form.phase_id,
    work_location_id: form.work_location_id,
    normal_hours: Number(form.normal_hours) || 0,
    ot_hours: Number(form.ot_hours) || 0,
    description: form.description.trim() || null,
  }

  try {
    if (props.editingEntry)
      await updateMyEntry(props.editingEntry.id, payload)
    else
      await createMyEntry(payload)
    emit('update:modelValue', false)
    emit('saved')
    toast.show('Timesheet line saved')
  }
  catch (e) {
    saveError.value = formatApiError(e, 'Could not save the line.')
  }
  finally {
    saving.value = false
  }
}
</script>

<template>
  <AttendanceFormDialog
    :model-value="modelValue"
    :title="editingEntry ? 'Edit time' : 'Add time'"
    icon="ri-time-line"
    :max-width="760"
    :saving="saving"
    :error="saveError"
    @update:model-value="emit('update:modelValue', $event)"
    @save="save"
    @clear-error="saveError = ''"
  >
    <VAlert
      v-if="editingEntry?.status === 'queried' && editingEntry.review_note"
      type="warning"
      variant="tonal"
      density="compact"
      class="mb-4"
    >
      Queried: {{ editingEntry.review_note }}
    </VAlert>
    <VRow class="dense-form-row">
      <VCol
        cols="12"
        sm="4"
      >
        <VTextField
          v-model="form.work_date"
          label="Work date *"
          type="date"
        />
      </VCol>
      <VCol
        cols="12"
        sm="8"
      >
        <VSelect
          v-model="form.category_id"
          :items="categoryOptions"
          label="Time category *"
        />
      </VCol>

      <template v-if="isChargeable">
        <VCol cols="12">
          <VAutocomplete
            v-model="form.job_id"
            :items="jobOptions"
            label="Job *"
            no-data-text="No active jobs in your team"
          />
        </VCol>
        <VCol
          cols="12"
          sm="6"
        >
          <VSelect
            v-model="form.role_id"
            :items="roleOptions"
            label="Role on engagement *"
          />
        </VCol>
        <VCol
          cols="12"
          sm="6"
        >
          <VSelect
            v-model="form.phase_id"
            :items="phaseOptions"
            label="Audit phase *"
          />
        </VCol>
      </template>
      <VCol
        v-else-if="form.category_id"
        cols="12"
      >
        <VSelect
          v-model="form.activity_id"
          :items="activityOptions"
          label="Activity code *"
        />
      </VCol>

      <VCol
        cols="12"
        sm="4"
      >
        <VSelect
          v-model="form.work_location_id"
          :items="locationOptions"
          label="Work location"
          clearable
        />
      </VCol>
      <VCol
        cols="6"
        sm="3"
      >
        <VTextField
          v-model="form.normal_hours"
          label="Normal hours"
          type="number"
          min="0"
          max="24"
          step="0.1"
        />
      </VCol>
      <VCol
        cols="6"
        sm="3"
      >
        <VTextField
          v-model="form.ot_hours"
          label="OT hours"
          type="number"
          min="0"
          max="24"
          step="0.1"
        />
      </VCol>
      <VCol
        cols="12"
        sm="2"
        class="d-flex align-center"
      >
        <span class="text-body-2 text-medium-emphasis">Total {{ totalHours.toFixed(1) }}</span>
      </VCol>
      <VCol cols="12">
        <VTextarea
          v-model="form.description"
          :label="isChargeable ? 'Work performed & WP ref *' : 'Notes'"
          :placeholder="isChargeable ? 'e.g. Revenue cut-off testing, WP C3' : ''"
          rows="2"
          auto-grow
        />
      </VCol>
    </VRow>
  </AttendanceFormDialog>
</template>
