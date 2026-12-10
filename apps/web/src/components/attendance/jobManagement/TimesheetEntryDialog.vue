<script setup lang="ts">
import type { JobListItem } from '@/api/attendance/jobLists'
import type { Job } from '@/api/attendance/jobs'
import JobListField from '@/components/attendance/jobManagement/JobListField.vue'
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
  staffUnitId?: string | null
}>()

const emit = defineEmits<{
  'update:modelValue': [value: boolean]
  saved: []
  listCreated: [item: JobListItem]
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

const selectedJob = computed(() => props.jobs.find(job => job.id === form.job_id) ?? null)

function remember(item: JobListItem) {
  emit('listCreated', item)
}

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
      await updateMyEntry(props.editingEntry.id, payload, props.staffUnitId)
    else
      await createMyEntry(payload, props.staffUnitId)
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
    :title="editingEntry ? 'Edit timesheet row' : 'Add timesheet row'"
    icon="ri-time-line"
    :max-width="720"
    :saving="saving"
    :error="saveError"
    :save-label="editingEntry ? 'Save' : 'Add'"
    :save-icon="editingEntry ? 'ri-save-line' : 'ri-add-line'"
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
    <div class="grid">
      <div class="span-5">
        <label class="field-label">Work Date <span class="req">*</span></label>
        <VTextField
          v-model="form.work_date"
          type="date"
          hide-details
        />
      </div>
      <div class="span-7">
        <JobListField
          :model-value="form.category_id || null"
          :items="categoryOptions"
          list-key="category"
          label="Time Category *"
          placeholder="Search a category"
          stacked
          @update:model-value="form.category_id = $event ?? ''"
          @created="remember"
        />
      </div>
    </div>

    <p
      v-if="!form.category_id"
      class="hint"
    >
      Chargeable time asks for an engagement. Other time asks for an activity.
    </p>

    <section
      v-if="isChargeable"
      class="block"
    >
      <label class="field-label">Engagement / Activity ID <span class="req">*</span></label>
      <VAutocomplete
        v-model="form.job_id"
        :items="jobOptions"
        placeholder="Search an engagement"
        no-data-text="No active engagements in your team"
        hide-details
      />
      <dl
        v-if="selectedJob"
        class="summary"
      >
        <div>
          <dt>Company / Activity Name</dt>
          <dd>{{ selectedJob.client?.full_name ?? '—' }}</dd>
        </div>
        <div>
          <dt>Entity Category (AFRC)</dt>
          <dd>{{ selectedJob.entity_category === 'pie' ? 'PIE (Listed)' : 'Non-PIE' }}</dd>
        </div>
        <div>
          <dt>HKEX Stock Code</dt>
          <dd>{{ selectedJob.stock_code || '—' }}</dd>
        </div>
        <div>
          <dt>Engagement Type & Period</dt>
          <dd>{{ selectedJob.engagement }}</dd>
        </div>
        <div v-if="selectedJob.report_date">
          <dt>Audit Report Date</dt>
          <dd>{{ selectedJob.report_date }}</dd>
        </div>
      </dl>
      <div class="grid mt">
        <div class="span-6">
          <JobListField
            :model-value="form.role_id"
            :items="roleOptions"
            list-key="role"
            label="Role on Engagement *"
            placeholder="Search a role"
            stacked
            clearable
            @update:model-value="form.role_id = $event"
            @created="remember"
          />
        </div>
        <div class="span-6">
          <JobListField
            :model-value="form.phase_id"
            :items="phaseOptions"
            list-key="phase"
            label="Audit Phase *"
            placeholder="Search a phase"
            stacked
            clearable
            @update:model-value="form.phase_id = $event"
            @created="remember"
          />
        </div>
      </div>
    </section>

    <section
      v-else-if="form.category_id"
      class="block"
    >
      <JobListField
        :model-value="form.activity_id"
        :items="activityOptions"
        list-key="activity"
        :parent-id="form.category_id"
        label="Engagement / Activity ID *"
        placeholder="Search an activity"
        stacked
        clearable
        @update:model-value="form.activity_id = $event"
        @created="remember"
      />
    </section>

    <section
      v-if="form.category_id"
      class="block"
    >
      <div class="grid">
        <div class="span-6">
          <JobListField
            :model-value="form.work_location_id"
            :items="locationOptions"
            list-key="location"
            label="Work Location"
            placeholder="Search a location"
            stacked
            clearable
            @update:model-value="form.work_location_id = $event"
            @created="remember"
          />
        </div>
        <div class="span-3">
          <label class="field-label">Normal Hours</label>
          <VTextField
            v-model="form.normal_hours"
            type="number"
            min="0"
            max="24"
            step="0.1"
            placeholder="0"
            hide-details
          />
        </div>
        <div class="span-3">
          <label class="field-label">Overtime (OT) Hours</label>
          <VTextField
            v-model="form.ot_hours"
            type="number"
            min="0"
            max="24"
            step="0.1"
            placeholder="0"
            hide-details
          />
        </div>
      </div>
      <p class="hint">
        Normal hours are up to 8 a day. Lunch is not included.
      </p>
      <div class="total">
        <span>Total Hours</span>
        <strong>{{ totalHours.toFixed(1) }}</strong>
      </div>
      <label class="field-label mt">
        Work Performed / Audit Area & WP Ref
        <span
          v-if="isChargeable"
          class="req"
        >*</span>
      </label>
      <VTextarea
        v-model="form.description"
        :placeholder="isChargeable ? 'Revenue cut-off testing, WP C3' : 'What you did'"
        rows="2"
        auto-grow
        hide-details
      />
    </section>
  </AttendanceFormDialog>
</template>

<style scoped>
.grid {
  display: grid;
  grid-template-columns: repeat(12, minmax(0, 1fr));
  gap: 16px;
}

.span-3 { grid-column: span 3; }
.span-5 { grid-column: span 5; }
.span-6 { grid-column: span 6; }
.span-7 { grid-column: span 7; }

.field-label {
  display: block;
  margin-bottom: 6px;
  font-size: 0.75rem;
  font-weight: 600;
  color: rgba(var(--v-theme-on-surface), 0.7);
}

.req { color: rgb(var(--v-theme-error)); }

.hint {
  margin: 6px 0 0;
  font-size: 0.75rem;
  line-height: 1.4;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.block {
  margin-top: 16px;
  padding: 16px;
  border: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
  border-radius: 12px;
}

.mt { margin-top: 16px; }

.summary {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px 16px;
  margin: 12px 0 0;
}

.summary div { min-width: 0; }

.summary dt {
  font-size: 0.75rem;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.summary dd {
  margin: 2px 0 0;
  font-size: 0.875rem;
}

.total {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  margin-top: 12px;
  padding: 10px 12px;
  border-radius: 8px;
  background: rgba(var(--v-theme-on-surface), 0.04);
  font-size: 0.875rem;
}

.total strong {
  font-size: 1.25rem;
}

@media (max-width: 700px) {
  .span-3,
  .span-5,
  .span-6,
  .span-7,
  .summary {
    grid-column: span 12;
    grid-template-columns: 1fr;
  }
}
</style>
