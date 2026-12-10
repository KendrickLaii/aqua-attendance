<script setup lang="ts">
import { addDays, mondayOf, toIsoDate } from '@/utils/shiftDisplay'

const from = defineModel<string>('from', { required: true })
const to = defineModel<string>('to', { required: true })

interface Preset {
  label: string
  range: () => [string, string]
}

function monthRange(offset: number): [string, string] {
  const now = new Date()

  return [
    toIsoDate(new Date(now.getFullYear(), now.getMonth() + offset, 1)),
    toIsoDate(new Date(now.getFullYear(), now.getMonth() + offset + 1, 0)),
  ]
}

function weekRange(offsetWeeks: number): [string, string] {
  const start = addDays(mondayOf(new Date()), offsetWeeks * 7)

  return [start, addDays(start, 6)]
}

function lastDays(count: number): [string, string] {
  const today = toIsoDate(new Date())

  return [addDays(today, 1 - count), today]
}

const presets: Preset[] = [
  { label: 'Today', range: () => lastDays(1) },
  { label: 'This week', range: () => weekRange(0) },
  { label: 'Last week', range: () => weekRange(-1) },
  { label: 'Last 7 days', range: () => lastDays(7) },
  { label: 'This month', range: () => monthRange(0) },
  { label: 'Last month', range: () => monthRange(-1) },
  { label: 'Last 30 days', range: () => lastDays(30) },
]

function isCurrent(preset: Preset) {
  const [start, end] = preset.range()

  return from.value === start && to.value === end
}

function apply(preset: Preset) {
  const [start, end] = preset.range()

  from.value = start
  to.value = end
}
</script>

<template>
  <div class="d-flex flex-wrap gap-1">
    <VChip
      v-for="preset in presets"
      :key="preset.label"
      size="small"
      :color="isCurrent(preset) ? 'primary' : undefined"
      :variant="isCurrent(preset) ? 'flat' : 'tonal'"
      @click="apply(preset)"
    >
      {{ preset.label }}
    </VChip>
  </div>
</template>
