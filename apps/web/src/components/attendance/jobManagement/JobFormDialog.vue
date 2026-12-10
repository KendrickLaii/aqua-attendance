<script setup lang="ts">
import { type Job, type JobPayload, createJob, updateJob } from '@/api/attendance/jobs'
import { formatApiError } from '@/utils/formatApiDetail'

interface Option { title: string; value: string }

const props = defineProps<{
  modelValue: boolean
  editingJob: Job | null
  teamOptions: Option[]
  clientOptions: Option[]
  staffOptions: Option[]
  defaultTeamId: string
}>()

const emit = defineEmits<{
  'update:modelValue': [value: boolean]
  saved: []
}>()

const toast = useToast()
const saving = ref(false)
const saveError = ref('')

const entityOptions = [
  { title: 'Non-PIE', value: 'non_pie' },
  { title: 'PIE (Listed)', value: 'pie' },
]

const statusOptions = [
  { title: 'Active', value: 'active' },
  { title: 'Closed', value: 'closed' },
]

const form = reactive({
  location_id: '',
  client_id: '',
  code: '',
  engagement: '',
  entity_category: 'non_pie' as JobPayload['entity_category'],
  stock_code: '',
  year_end: '',
  partner_id: null as string | null,
  eqr_id: null as string | null,
  manager_id: null as string | null,
  budget_hours: '',
  report_date: '',
  status: 'active' as JobPayload['status'],
  notes: '',
})

const archiveDeadline = computed(() => {
  if (!form.report_date)
    return '—'
  const d = new Date(`${form.report_date}T00:00:00`)

  d.setDate(d.getDate() + 60)

  return d.toLocaleDateString('en-CA')
})

watch(() => props.modelValue, open => {
  if (!open)
    return
  saveError.value = ''

  const j = props.editingJob

  Object.assign(form, {
    location_id: j?.location_id ?? props.defaultTeamId,
    client_id: j?.client_id ?? '',
    code: j?.code ?? '',
    engagement: j?.engagement ?? '',
    entity_category: j?.entity_category ?? 'non_pie',
    stock_code: j?.stock_code ?? '',
    year_end: j?.year_end ?? '',
    partner_id: j?.partner_id ?? null,
    eqr_id: j?.eqr_id ?? null,
    manager_id: j?.manager_id ?? null,
    budget_hours: j?.budget_hours != null ? String(j.budget_hours) : '',
    report_date: j?.report_date ?? '',
    status: j?.status ?? 'active',
    notes: j?.notes ?? '',
  })
})

function text(value: string) {
  return value.trim() || null
}

async function save() {
  if (!form.location_id || !form.client_id || !form.code.trim() || !form.engagement.trim()) {
    saveError.value = 'Team, Client, Job code and Engagement are required.'

    return
  }
  saving.value = true
  saveError.value = ''

  const payload: JobPayload = {
    location_id: form.location_id,
    client_id: form.client_id,
    code: form.code.trim(),
    engagement: form.engagement.trim(),
    entity_category: form.entity_category,
    stock_code: text(form.stock_code),
    year_end: text(form.year_end),
    partner_id: form.partner_id || null,
    eqr_id: form.eqr_id || null,
    manager_id: form.manager_id || null,
    budget_hours: form.budget_hours.trim() ? Number(form.budget_hours) : null,
    report_date: form.report_date || null,
    status: form.status,
    notes: text(form.notes),
  }

  try {
    if (props.editingJob)
      await updateJob(props.editingJob.id, payload)
    else
      await createJob(payload)
    emit('update:modelValue', false)
    emit('saved')
    toast.show(`Job ${payload.code} saved`)
  }
  catch (e) {
    saveError.value = formatApiError(e, 'Could not save job.')
  }
  finally {
    saving.value = false
  }
}
</script>

<template>
  <AttendanceFormDialog
    :model-value="modelValue"
    :title="editingJob ? `Edit job ${editingJob.code}` : 'Add Job'"
    icon="ri-briefcase-4-line"
    :max-width="900"
    :saving="saving"
    :error="saveError"
    @update:model-value="emit('update:modelValue', $event)"
    @save="save"
    @clear-error="saveError = ''"
  >
    <h5 class="text-caption text-medium-emphasis mb-2">
      Engagement
    </h5>
    <VRow class="dense-form-row">
      <VCol
        cols="12"
        sm="6"
        md="4"
      >
        <VSelect
          v-model="form.location_id"
          :items="teamOptions"
          label="Team *"
        />
      </VCol>
      <VCol
        cols="12"
        sm="6"
        md="8"
      >
        <VAutocomplete
          v-model="form.client_id"
          :items="clientOptions"
          label="Client *"
        />
      </VCol>
      <VCol
        cols="12"
        sm="6"
        md="4"
      >
        <VTextField
          v-model="form.code"
          label="Job code *"
          placeholder="JY103-AA23"
          maxlength="50"
        />
      </VCol>
      <VCol
        cols="12"
        sm="6"
        md="8"
      >
        <VTextField
          v-model="form.engagement"
          label="Engagement type & period *"
          placeholder="Annual Audit 2023"
          maxlength="255"
        />
      </VCol>
      <VCol
        cols="12"
        sm="4"
      >
        <VSelect
          v-model="form.entity_category"
          :items="entityOptions"
          label="Entity category"
        />
      </VCol>
      <VCol
        cols="12"
        sm="4"
      >
        <VTextField
          v-model="form.stock_code"
          label="Stock code"
          placeholder="01259.HK"
          maxlength="50"
        />
      </VCol>
      <VCol
        cols="12"
        sm="4"
      >
        <VTextField
          v-model="form.year_end"
          label="Year end"
          placeholder="31-Dec"
          maxlength="20"
        />
      </VCol>
    </VRow>

    <h5 class="text-caption text-medium-emphasis mb-2 mt-4">
      People
    </h5>
    <VRow class="dense-form-row">
      <VCol
        cols="12"
        md="4"
      >
        <VAutocomplete
          v-model="form.partner_id"
          :items="staffOptions"
          label="Engagement partner"
          clearable
        />
      </VCol>
      <VCol
        cols="12"
        md="4"
      >
        <VAutocomplete
          v-model="form.eqr_id"
          :items="staffOptions"
          label="EQR"
          clearable
        />
      </VCol>
      <VCol
        cols="12"
        md="4"
      >
        <VAutocomplete
          v-model="form.manager_id"
          :items="staffOptions"
          label="Engagement manager"
          clearable
        />
      </VCol>
    </VRow>

    <h5 class="text-caption text-medium-emphasis mb-2 mt-4">
      Budget & dates
    </h5>
    <VRow class="dense-form-row">
      <VCol
        cols="12"
        sm="6"
        md="3"
      >
        <VTextField
          v-model="form.budget_hours"
          label="Budget hours"
          type="number"
          min="0"
          step="0.5"
        />
      </VCol>
      <VCol
        cols="12"
        sm="6"
        md="3"
      >
        <VTextField
          v-model="form.report_date"
          label="Audit report date"
          type="date"
        />
      </VCol>
      <VCol
        cols="12"
        sm="6"
        md="3"
      >
        <VTextField
          :model-value="archiveDeadline"
          label="Archiving deadline (+60 days)"
          readonly
          disabled
        />
      </VCol>
      <VCol
        cols="12"
        sm="6"
        md="3"
      >
        <VSelect
          v-model="form.status"
          :items="statusOptions"
          label="Status"
        />
      </VCol>
      <VCol cols="12">
        <VTextarea
          v-model="form.notes"
          label="Notes"
          rows="2"
          auto-grow
        />
      </VCol>
    </VRow>
  </AttendanceFormDialog>
</template>
