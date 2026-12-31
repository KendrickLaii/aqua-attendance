<script setup lang="ts">
import type { ShiftTemplate } from '@/api/attendance/shifts'
import { hhmm } from '@/utils/shiftDisplay'

const props = defineProps<{
  templates: ShiftTemplate[]
  selectedId?: string | null
  maxHeight?: number
}>()

const emit = defineEmits<{
  pick: [template: ShiftTemplate]
}>()

const query = ref('')

const visible = computed(() => {
  const term = query.value.trim().toLowerCase()
  if (!term)
    return props.templates

  return props.templates.filter(template =>
    [template.name, hhmm(template.start_time), hhmm(template.end_time)]
      .some(value => value.toLowerCase().includes(term)),
  )
})
</script>

<template>
  <div>
    <VTextField
      v-model="query"
      placeholder="Search templates"
      prepend-inner-icon="ri-search-line"
      density="compact"
      hide-details
      clearable
      class="mb-2"
    />
    <VList
      density="compact"
      class="border rounded template-picker-list"
      :style="{ maxHeight: `${maxHeight ?? 240}px` }"
    >
      <VListItem
        v-for="template in visible"
        :key="template.id"
        :active="selectedId === template.id"
        @click="emit('pick', template)"
      >
        <template #prepend>
          <span
            class="legend-dot me-3"
            :style="{ background: template.color }"
          />
        </template>
        <VListItemTitle>{{ template.name }}</VListItemTitle>
        <template #append>
          <span class="text-caption text-medium-emphasis ms-4">
            {{ hhmm(template.start_time) }}–{{ hhmm(template.end_time) }}
          </span>
        </template>
      </VListItem>
      <VListItem
        v-if="!visible.length"
        title="No matching templates"
      />
    </VList>
  </div>
</template>

<style scoped>
.template-picker-list {
  overflow: auto;
}

.legend-dot {
  display: inline-block;
  border-radius: 3px;
  block-size: 10px;
  inline-size: 10px;
}
</style>
