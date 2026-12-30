<script setup lang="ts">
import { type JobListItem, type JobListKey, createJobListItem } from '@/api/attendance/jobLists'
import { useAttendanceAuthStore } from '@/stores/useAttendanceAuthStore'
import { isStaffPortal } from '@/utils/attendanceSession'
import { formatApiError } from '@/utils/formatApiDetail'

const props = defineProps<{
  modelValue: string | null
  items: { title: string; value: string }[]
  listKey: JobListKey
  label: string
  clearable?: boolean
  parentId?: string | null
  density?: 'default' | 'comfortable' | 'compact'
  hideDetails?: boolean
  placeholder?: string

  /** Put the label above the field so long Excel names do not sit inside the box. */
  stacked?: boolean
}>()

const emit = defineEmits<{
  'update:modelValue': [value: string | null]
  created: [item: JobListItem]
}>()

const ADD = '__add_list_item__'

const authStore = useAttendanceAuthStore()
const canAdd = computed(() => !isStaffPortal() && authStore.isAdmin)
const search = ref('')
const addOpen = ref(false)
const addLabel = ref('')
const addCode = ref('')
const addChargeable = ref(false)
const addError = ref('')
const adding = ref(false)

const showAdd = computed(() => {
  const typed = search.value.trim()
  if (!canAdd.value || typed.length < 1)
    return false
  if (props.listKey === 'activity' && !props.parentId)
    return false

  return !props.items.some(item => item.title.toLowerCase() === typed.toLowerCase())
})

const displayItems = computed(() => {
  const rows = [...props.items]
  if (showAdd.value)
    rows.push({ title: `Add "${search.value.trim()}"`, value: ADD })

  return rows
})

function onPick(value: string | null) {
  if (value === ADD) {
    addLabel.value = search.value.trim()
    addCode.value = addLabel.value
      .toUpperCase()
      .replace(/[^A-Z0-9]+/g, '-')
      .replace(/^-|-$/g, '')
      .slice(0, 30)
    addChargeable.value = false
    addError.value = ''
    addOpen.value = true
    search.value = ''

    return
  }
  emit('update:modelValue', value)
}

async function confirmAdd() {
  const label = addLabel.value.trim()
  if (!label) {
    addError.value = 'Enter a name.'

    return
  }
  adding.value = true
  addError.value = ''
  try {
    const created = await createJobListItem({
      list_key: props.listKey,
      label,
      code: props.listKey === 'activity' ? addCode.value : null,
      parent_id: props.listKey === 'activity' ? props.parentId ?? null : null,
      is_chargeable: props.listKey === 'category' ? addChargeable.value : false,
      sort_order: props.items.length,
    })

    emit('created', created)
    emit('update:modelValue', created.id)
    addOpen.value = false
  }
  catch (e) {
    addError.value = formatApiError(e, 'Could not add this to Reference Lists.')
  }
  finally {
    adding.value = false
  }
}
</script>

<template>
  <div>
    <label
      v-if="stacked && label"
      class="stack-label"
    >{{ label }}</label>
    <VAutocomplete
      :model-value="modelValue"
      :items="displayItems"
      :label="stacked ? undefined : label"
      :placeholder="placeholder || (stacked ? 'Search or type a new name' : undefined)"
      :clearable="clearable"
      :density="density"
      :hide-details="hideDetails"
      no-data-text="No matches. Type a name to add it."
      @update:model-value="onPick"
      @update:search="search = $event"
    >
      <template #item="{ props: itemProps, item }">
        <VListItem
          v-bind="itemProps"
          :prepend-icon="item.value === ADD ? 'ri-add-line' : undefined"
        />
      </template>
    </VAutocomplete>
    <AttendanceFormDialog
      v-model="addOpen"
      title="Add to Reference Lists"
      icon="ri-play-list-add-line"
      :max-width="440"
      :saving="adding"
      :error="addError"
      save-label="Add"
      save-icon="ri-add-line"
      persistent
      @save="confirmAdd"
      @clear-error="addError = ''"
    >
      <p class="text-body-2 mb-4">
        This name is saved to Reference Lists and selected on this form.
      </p>
      <label class="stack-label">Name *</label>
      <VTextField
        v-model="addLabel"
        placeholder="Audit Senior"
        maxlength="120"
        class="mb-4"
      />
      <template v-if="listKey === 'activity'">
        <label class="stack-label">Code *</label>
        <VTextField
          v-model="addCode"
          placeholder="NC-CPD"
          maxlength="30"
          class="mb-4"
        />
      </template>
      <VCheckbox
        v-if="listKey === 'category'"
        v-model="addChargeable"
        label="Chargeable time"
        hint="Chargeable time asks for an engagement. Other time asks for an activity."
        persistent-hint
      />
    </AttendanceFormDialog>
  </div>
</template>

<style scoped>
.stack-label {
  display: block;
  margin-bottom: 6px;
  font-size: 0.75rem;
  font-weight: 600;
  color: rgba(var(--v-theme-on-surface), 0.7);
}
</style>
