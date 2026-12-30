<script setup lang="ts">
import { type Job, type JobPayload, createJob, updateJob } from '@/api/attendance/jobs'
import type { StaffDirectoryEntry } from '@/api/attendance/timesheets'
import StaffPicker from '@/components/attendance/jobManagement/StaffPicker.vue'
import { formatApiError } from '@/utils/formatApiDetail'

interface Option { title: string; value: string }

interface ClientOption extends Option {
  entity_category?: 'pie' | 'non_pie' | null
  stock_code?: string | null
}

const props = defineProps<{
  modelValue: boolean
  editingJob: Job | null
  teamOptions: Option[]
  clientOptions: ClientOption[]
  staffOptions: StaffDirectoryEntry[]
  defaultTeamId: string
}>()

const emit = defineEmits<{
  'update:modelValue': [value: boolean]
  saved: []
}>()

const toast = useToast()
const saving = ref(false)
const saveError = ref('')
const applyingClient = ref(false)
const filledFromClient = ref(false)

const entityOptions = [
  { title: 'Non-PIE', value: 'non_pie' },
  { title: 'PIE (Listed)', value: 'pie' },
]

const statusOptions = [
  { title: 'Active', value: 'active' },
  { title: 'Closed', value: 'closed' },
]

const peopleRoles = [
  { field: 'partner_id', label: 'Engagement Partner (EP)', note: 'They will see only the timesheet lines assigned to them.' },
  { field: 'eqr_id', label: 'EQR / EQCR Partner', note: '' },
  { field: 'manager_id', label: 'Engagement Manager', note: 'They will see only the timesheet lines assigned to them.' },
] as const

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

function applyClient(clientId: string) {
  const client = props.clientOptions.find(item => item.value === clientId)
  if (!client)
    return
  form.entity_category = client.entity_category === 'pie' ? 'pie' : 'non_pie'
  form.stock_code = client.stock_code ?? ''
  filledFromClient.value = true
}

watch(() => props.modelValue, open => {
  if (!open)
    return
  saveError.value = ''
  filledFromClient.value = false
  applyingClient.value = true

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
  nextTick(() => {
    applyingClient.value = false
  })
})

watch(() => form.client_id, clientId => {
  if (applyingClient.value || !props.modelValue || !clientId)
    return
  applyClient(clientId)
})

function text(value: string) {
  return value.trim() || null
}

async function save() {
  if (!form.location_id || !form.client_id || !form.code.trim() || !form.engagement.trim()) {
    saveError.value = 'Team, Client Code, Engagement / Activity ID and Engagement Type & Period are required.'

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
    :title="editingJob ? `Edit ${editingJob.code}` : 'Add engagement'"
    icon="ri-briefcase-4-line"
    :max-width="880"
    :saving="saving"
    :error="saveError"
    :save-label="editingJob ? 'Save' : 'Add'"
    :save-icon="editingJob ? 'ri-save-line' : 'ri-add-line'"
    @update:model-value="emit('update:modelValue', $event)"
    @save="save"
    @clear-error="saveError = ''"
  >
    <section class="block">
      <h3 class="block-title">
        Engagement
      </h3>
      <div class="grid">
        <div class="span-4">
          <label class="field-label">Team <span class="req">*</span></label>
          <VSelect
            v-model="form.location_id"
            :items="teamOptions"
            placeholder="Select a team"
            hide-details
          />
        </div>
        <div class="span-8">
          <label class="field-label">Client <span class="req">*</span></label>
          <VAutocomplete
            v-model="form.client_id"
            :items="clientOptions"
            placeholder="Search a client"
            hide-details
          />
          <p class="hint">
            Entity Category and HKEX Stock Code are copied from this client.
          </p>
        </div>
        <div class="span-4">
          <label class="field-label">Engagement / Activity ID <span class="req">*</span></label>
          <VTextField
            v-model="form.code"
            placeholder="JY103-AA23"
            maxlength="50"
            hide-details
          />
        </div>
        <div class="span-8">
          <label class="field-label">Engagement Type & Period <span class="req">*</span></label>
          <VTextField
            v-model="form.engagement"
            placeholder="Annual Audit 2023"
            maxlength="255"
            hide-details
          />
        </div>
        <div class="span-4">
          <label class="field-label">Entity Category (AFRC)</label>
          <VSelect
            v-model="form.entity_category"
            :items="entityOptions"
            hide-details
          />
        </div>
        <div class="span-4">
          <label class="field-label">HKEX Stock Code</label>
          <VTextField
            v-model="form.stock_code"
            placeholder="01259.HK or Private"
            maxlength="50"
            hide-details
          />
          <p
            v-if="filledFromClient"
            class="hint"
          >
            Copied from the client. Change it only for this engagement.
          </p>
        </div>
        <div class="span-4">
          <label class="field-label">FYE</label>
          <VTextField
            v-model="form.year_end"
            placeholder="31-Dec"
            maxlength="20"
            hide-details
          />
        </div>
      </div>
    </section>

    <section class="block">
      <h3 class="block-title">
        People
      </h3>
      <div class="grid">
        <StaffPicker
          v-for="role in peopleRoles"
          :key="role.field"
          class="span-4"
          :model-value="form[role.field]"
          :people="staffOptions"
          :label="role.label"
          :team-id="form.location_id"
          :cross-team-note="role.note"
          stacked
          allow-no-login
          @update:model-value="form[role.field] = typeof $event === 'string' ? $event : null"
        />
      </div>
    </section>

    <section class="block">
      <h3 class="block-title">
        Budget and dates
      </h3>
      <div class="grid">
        <div class="span-4">
          <label class="field-label">Budgeted Hours</label>
          <VTextField
            v-model="form.budget_hours"
            type="number"
            min="0"
            step="0.5"
            placeholder="0"
            hide-details
          />
        </div>
        <div class="span-4">
          <label class="field-label">Audit Report Date</label>
          <VTextField
            v-model="form.report_date"
            type="date"
            hide-details
          />
        </div>
        <div class="span-4">
          <label class="field-label">Status</label>
          <VSelect
            v-model="form.status"
            :items="statusOptions"
            hide-details
          />
        </div>
        <div class="span-12">
          <div class="deadline">
            <span>HKSA 230 Archiving Deadline (+60d)</span>
            <strong>{{ archiveDeadline }}</strong>
          </div>
        </div>
        <div class="span-12">
          <label class="field-label">Notes</label>
          <VTextarea
            v-model="form.notes"
            rows="2"
            auto-grow
            placeholder="Optional"
            hide-details
          />
        </div>
      </div>
    </section>
  </AttendanceFormDialog>
</template>

<style scoped>
.block + .block {
  margin-top: 16px;
}

.block-title {
  margin-bottom: 12px;
  font-size: 0.875rem;
  font-weight: 600;
}

.grid {
  display: grid;
  grid-template-columns: repeat(12, minmax(0, 1fr));
  gap: 16px;
}

.span-4 { grid-column: span 4; }
.span-8 { grid-column: span 8; }
.span-12 { grid-column: span 12; }

.field-label {
  display: block;
  margin-bottom: 6px;
  font-size: 0.75rem;
  font-weight: 600;
  color: rgba(var(--v-theme-on-surface), 0.7);
}

.req { color: rgb(var(--v-theme-error)); }

.hint {
  margin: 4px 0 0;
  font-size: 0.75rem;
  line-height: 1.4;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.deadline {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  min-height: 40px;
  padding: 8px 12px;
  border-radius: 8px;
  background: rgba(var(--v-theme-on-surface), 0.04);
  font-size: 0.875rem;
}

@media (max-width: 700px) {
  .span-4,
  .span-8 {
    grid-column: span 12;
  }
}
</style>
