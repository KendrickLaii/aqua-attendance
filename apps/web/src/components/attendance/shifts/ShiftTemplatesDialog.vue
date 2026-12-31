<script setup lang="ts">
import {
  type ShiftTemplate,
  type ShiftTemplatePayload,
  createShiftTemplate,
  deleteShiftTemplate,
  updateShiftTemplate,
} from '@/api/attendance/shifts'
import HelpBubble from '@/components/attendance/HelpBubble.vue'
import ShiftTimeField from '@/components/attendance/shifts/ShiftTimeField.vue'
import { useBranding } from '@/composables/useBranding'
import { useAttendanceAuthStore } from '@/stores/useAttendanceAuthStore'
import { formatApiError } from '@/utils/formatApiDetail'
import { SHIFT_COLORS, hhmm, normalizeHhmm, timeToMinutes } from '@/utils/shiftDisplay'
import { SHIFT_TEMPLATES_DIALOG_HINT } from '@/utils/shiftStaffCopy'

const props = defineProps<{
  modelValue: boolean
  templates: ShiftTemplate[]
  locationId: string | null
}>()

const emit = defineEmits<{
  'update:modelValue': [value: boolean]
  changed: []
}>()

const { t } = useBranding()
const authStore = useAttendanceAuthStore()
const saving = ref(false)
const error = ref('')
const editingId = ref<string | null>(null)
const deleteTarget = ref<ShiftTemplate | null>(null)
const deleting = ref(false)
const deleteError = ref('')
const allTeams = ref(false)
const templateSearch = ref('')

const visibleTemplates = computed(() => {
  const term = templateSearch.value.trim().toLowerCase()
  if (!term)
    return props.templates

  return props.templates.filter(template =>
    [template.name, hhmm(template.start_time), hhmm(template.end_time)]
      .some(value => value.toLowerCase().includes(term)),
  )
})

const emptyForm = () => ({ name: '', start_time: '09:00', end_time: '13:00', color: SHIFT_COLORS[0] as string })
const form = reactive(emptyForm())

function canManage(template: ShiftTemplate) {
  return Boolean(template.location_id) || authStore.isSuperAdmin
}

const startHhmm = computed(() => normalizeHhmm(form.start_time))
const endHhmm = computed(() => normalizeHhmm(form.end_time))

const canSave = computed(() =>
  form.name.trim().length > 0
  && Boolean(startHhmm.value && endHhmm.value)
  && timeToMinutes(endHhmm.value!) > timeToMinutes(startHhmm.value!)
  && (Boolean(editingId.value) || Boolean(props.locationId) || allTeams.value),
)

watch(() => props.modelValue, open => {
  if (open)
    resetForm()
})

function resetForm() {
  editingId.value = null
  error.value = ''
  allTeams.value = false
  Object.assign(form, emptyForm())
}

function edit(template: ShiftTemplate) {
  if (!canManage(template))
    return
  editingId.value = template.id
  error.value = ''
  allTeams.value = !template.location_id
  Object.assign(form, { name: template.name, start_time: hhmm(template.start_time), end_time: hhmm(template.end_time), color: template.color })
}

async function save() {
  if (!canSave.value)
    return
  saving.value = true
  error.value = ''

  const payload: ShiftTemplatePayload = {
    ...form,
    name: form.name.trim(),
    start_time: startHhmm.value ?? form.start_time,
    end_time: endHhmm.value ?? form.end_time,
  }

  try {
    if (editingId.value) {
      await updateShiftTemplate(editingId.value, payload)
    }
    else {
      await createShiftTemplate({
        ...payload,
        location_id: allTeams.value ? null : props.locationId,
        sort_order: props.templates.length,
      })
    }
    resetForm()
    emit('changed')
  }
  catch (e) {
    error.value = formatApiError(e, 'Could not save template.')
  }
  finally {
    saving.value = false
  }
}

async function confirmDelete() {
  if (!deleteTarget.value)
    return
  deleting.value = true
  deleteError.value = ''
  try {
    await deleteShiftTemplate(deleteTarget.value.id)
    if (editingId.value === deleteTarget.value.id)
      resetForm()
    deleteTarget.value = null
    emit('changed')
  }
  catch (e) {
    deleteError.value = formatApiError(e, 'Could not delete template.')
  }
  finally {
    deleting.value = false
  }
}
</script>

<template>
  <VDialog
    :model-value="modelValue"
    max-width="560"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <VCard>
      <VCardTitle class="d-flex align-center">
        Shift templates
        <HelpBubble :text="t(SHIFT_TEMPLATES_DIALOG_HINT)" />
      </VCardTitle>
      <VCardText>
        <p
          v-if="!locationId && !authStore.isSuperAdmin"
          class="text-body-2 text-medium-emphasis mb-4"
        >
          Select a {{ t('location') }} on the shift board first. Templates belong to that {{ t('location') }} only.
        </p>
        <VTextField
          v-if="templates.length"
          v-model="templateSearch"
          placeholder="Search templates"
          prepend-inner-icon="ri-search-line"
          density="compact"
          hide-details
          clearable
          class="mb-3"
        />
        <VList
          v-if="visibleTemplates.length"
          density="compact"
          class="mb-4 border rounded template-dialog-list"
        >
          <VListItem
            v-for="template in visibleTemplates"
            :key="template.id"
            :active="editingId === template.id"
          >
            <template #prepend>
              <VAvatar
                :color="template.color"
                size="16"
                class="me-3"
              />
            </template>
            <VListItemTitle>{{ template.name }}</VListItemTitle>
            <VListItemSubtitle>
              {{ hhmm(template.start_time) }}–{{ hhmm(template.end_time) }}
              <template v-if="!template.location_id">
                · All teams
              </template>
            </VListItemSubtitle>
            <template
              v-if="canManage(template)"
              #append
            >
              <IconBtn
                size="small"
                aria-label="Edit template"
                @click="edit(template)"
              >
                <VIcon icon="ri-pencil-line" />
              </IconBtn>
              <IconBtn
                size="small"
                aria-label="Delete template"
                @click="deleteError = ''; deleteTarget = template"
              >
                <VIcon icon="ri-delete-bin-line" />
              </IconBtn>
            </template>
          </VListItem>
        </VList>
        <p
          v-else
          class="text-body-2 mb-4"
        >
          {{ templates.length ? 'No matching templates.' : 'No templates yet.' }}
        </p>

        <div class="text-subtitle-2 mb-2">
          {{ editingId ? 'Edit template' : 'New template' }}
        </div>
        <VAlert
          v-if="error"
          type="error"
          variant="tonal"
          density="compact"
          class="mb-3"
        >
          {{ error }}
        </VAlert>
        <VRow>
          <VCol
            v-if="authStore.isSuperAdmin && !editingId"
            cols="12"
          >
            <VCheckbox
              v-model="allTeams"
              label="All teams"
              density="compact"
              hide-details
            />
          </VCol>
          <VCol cols="12">
            <VTextField
              v-model="form.name"
              label="Name"
              placeholder="Morning"
              density="comfortable"
            />
          </VCol>
          <VCol cols="6">
            <ShiftTimeField
              v-model="form.start_time"
              label="Start"
            />
          </VCol>
          <VCol cols="6">
            <ShiftTimeField
              v-model="form.end_time"
              label="End"
            />
          </VCol>
          <VCol cols="12">
            <div class="d-flex flex-wrap gap-2">
              <VBtn
                v-for="c in SHIFT_COLORS"
                :key="c"
                :color="c"
                :variant="form.color === c ? 'flat' : 'tonal'"
                size="small"
                icon
                :aria-label="`Colour ${c}`"
                @click="form.color = c"
              >
                <VIcon
                  v-if="form.color === c"
                  icon="ri-check-line"
                />
              </VBtn>
            </div>
          </VCol>
        </VRow>
      </VCardText>
      <VCardActions>
        <VBtn
          v-if="editingId"
          variant="text"
          @click="resetForm"
        >
          Cancel edit
        </VBtn>
        <VSpacer />
        <VBtn
          variant="text"
          @click="emit('update:modelValue', false)"
        >
          Close
        </VBtn>
        <VBtn
          color="primary"
          :loading="saving"
          :disabled="!canSave"
          @click="save"
        >
          {{ editingId ? 'Save' : 'Add' }}
        </VBtn>
      </VCardActions>
    </VCard>

    <AttendanceConfirmDialog
      :model-value="!!deleteTarget"
      :title="`Delete ${deleteTarget?.name ?? 'template'}?`"
      :loading="deleting"
      :error="deleteError"
      @update:model-value="!$event && (deleteTarget = null)"
      @confirm="confirmDelete"
      @clear-error="deleteError = ''"
    >
      已經排咗嘅更會保留原本嘅時間同顏色。
    </AttendanceConfirmDialog>
  </VDialog>
</template>

<style scoped>
.template-dialog-list {
  max-height: 240px;
  overflow: auto;
}
</style>
