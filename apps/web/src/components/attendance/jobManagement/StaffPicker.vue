<script setup lang="ts">
import type { StaffDirectoryEntry } from '@/api/attendance/timesheets'
import { personName } from '@/utils/timesheetDisplay'

const props = defineProps<{
  modelValue: string | string[] | null
  people: StaffDirectoryEntry[]
  label: string
  teamId?: string | null
  excludeId?: string | null
  multiple?: boolean
  stacked?: boolean
  hint?: string

  /** Shown after the cross-team sentence. */
  crossTeamNote?: string

  /** Engagement roles may name someone who has no login yet. */
  allowNoLogin?: boolean
}>()

const emit = defineEmits<{
  'update:modelValue': [value: string | string[] | null]
}>()

const search = ref('')
const menuOpen = ref(false)

const byId = computed(() => new Map(props.people.map(p => [p.id, p])))

const selectedIds = computed(() =>
  Array.isArray(props.modelValue) ? props.modelValue : props.modelValue ? [props.modelValue] : [])

const isOtherTeam = (p: StaffDirectoryEntry) => !!props.teamId && p.team_id !== props.teamId
const titleOf = (p: StaffDirectoryEntry) => `${personName(p)} · ${p.code}`

const blockedReason = (p: StaffDirectoryEntry) => {
  if (!p.is_active)
    return 'Inactive'

  return !p.has_login ? 'No login account' : ''
}

const teamName = computed(() => props.people.find(p => p.team_id === props.teamId)?.team ?? '')

const filterTeam = ref('')
const filterGrade = ref('')

const candidates = computed(() => props.people.filter(p => p.is_active && p.id !== props.excludeId))

const teamChoices = computed(() => [...new Map(candidates.value.map(p => [p.team_id, p.team]))]
  .map(([value, title]) => ({ title, value }))
  .sort((a, b) => Number(b.value === props.teamId) - Number(a.value === props.teamId) || a.title.localeCompare(b.title)))

const gradeChoices = computed(() => [...new Set(candidates.value.map(p => p.grade).filter((g): g is string => !!g))]
  .sort((a, b) => a.localeCompare(b)))

watch(menuOpen, open => {
  if (!open) {
    filterTeam.value = ''
    filterGrade.value = ''
  }
})

const items = computed(() => {
  const chosen = new Set(selectedIds.value)
  const single = !props.multiple && selectedIds.value[0] ? byId.value.get(selectedIds.value[0]) : undefined
  const typed = (search.value ?? '').trim().toLowerCase()

  // A single select shows the chosen title as its search text.
  const query = single && (!menuOpen.value || typed === titleOf(single).toLowerCase()) ? '' : typed

  const matches = props.people.filter(p => {
    if (!chosen.has(p.id) && (p.id === props.excludeId || !p.is_active))
      return false
    if ((filterTeam.value && p.team_id !== filterTeam.value) || (filterGrade.value && p.grade !== filterGrade.value))
      return false

    return !query || `${titleOf(p)} ${p.team} ${p.grade ?? ''}`.toLowerCase().includes(query)
  })

  // Selectable people come first inside each group.
  const rank = (p: StaffDirectoryEntry) => (isOtherTeam(p) ? 2 : 0) + (!props.allowNoLogin && !p.has_login ? 1 : 0)
  const ordered = [...matches].sort((a, b) => rank(a) - rank(b))

  // Chosen people stay in the list so their chips keep a name while searching.
  const shown = new Set(ordered.map(p => p.id))
  const kept = props.people.filter(p => chosen.has(p.id) && !shown.has(p.id))

  return [...ordered, ...kept].map((p, i) => {
    const other = isOtherTeam(p)
    const hidden = i >= ordered.length
    const first = !hidden && (i === 0 || isOtherTeam(ordered[i - 1]) !== other)
    const reason = blockedReason(p)
    const disabled = !chosen.has(p.id) && !!reason && !(props.allowNoLogin && p.is_active)

    return {
      title: titleOf(p),
      value: p.id,
      person: p,
      other,
      reason,
      hidden,
      header: first && props.teamId ? (other ? 'Other teams' : `This team${teamName.value ? ` (${teamName.value})` : ''}`) : '',
      props: { disabled },
    }
  })
})

const outsiders = computed(() => selectedIds.value
  .map(id => byId.value.get(id))
  .filter((p): p is StaffDirectoryEntry => !!p && isOtherTeam(p)))

const unusable = computed(() => selectedIds.value
  .map(id => byId.value.get(id))
  .filter((p): p is StaffDirectoryEntry => !!p && !!blockedReason(p)))

const notice = computed(() => {
  const list = outsiders.value.map(p => `${personName(p)} (${p.team})`).join(', ')
  if (!list)
    return ''

  return `${list} ${outsiders.value.length === 1 ? 'is' : 'are'} from another team. ${props.crossTeamNote ?? ''}`
})

function remove(id: string) {
  emit('update:modelValue', selectedIds.value.filter(v => v !== id))
}

function onPick(value: string | string[] | null) {
  emit('update:modelValue', value)
  if (props.multiple)
    search.value = ''
}
</script>

<template>
  <div>
    <label
      v-if="stacked"
      class="stack-label"
    >{{ label }}</label>
    <VAutocomplete
      v-model:search="search"
      v-model:menu="menuOpen"
      :model-value="modelValue"
      :items="items"
      :label="stacked ? undefined : label"
      :aria-label="label"
      :multiple="multiple"
      :chips="multiple"
      :hint="hint"
      :persistent-hint="!!hint"
      placeholder="Search name, code or team"
      no-data-text="No matching staff"
      no-filter
      clearable
      @update:model-value="onPick"
    >
      <template
        v-if="multiple"
        #prepend-item
      >
        <div
          class="picker-filters"
          @keydown.stop
        >
          <select
            v-model="filterTeam"
            aria-label="Filter by Team"
          >
            <option value="">
              All Teams
            </option>
            <option
              v-for="team in teamChoices"
              :key="team.value"
              :value="team.value"
            >
              {{ team.title }}
            </option>
          </select>
          <select
            v-model="filterGrade"
            aria-label="Filter by Firm Grade"
          >
            <option value="">
              All grades
            </option>
            <option
              v-for="grade in gradeChoices"
              :key="grade"
              :value="grade"
            >
              {{ grade }}
            </option>
          </select>
        </div>
        <VListItem
          v-if="items.length && items.every(i => i.hidden)"
          title="No matching staff"
        />
      </template>
      <template #chip="{ item }">
        <VChip
          size="small"
          :closable="multiple"
          :color="item.raw.other ? 'warning' : 'primary'"
          :prepend-icon="item.raw.other ? 'ri-arrow-left-right-line' : undefined"
          @click:close="remove(item.value)"
        >
          {{ item.raw.person ? personName(item.raw.person) : item.title }}<template v-if="item.raw.other">
            &nbsp;· {{ item.raw.person.team }}
          </template>
        </VChip>
      </template>
      <template #item="{ props: itemProps, item }">
        <VListSubheader
          v-if="item.raw.header"
          class="font-weight-bold"
        >
          {{ item.raw.header }}
        </VListSubheader>
        <VListItem
          v-if="!item.raw.hidden"
          v-bind="itemProps"
          :subtitle="[item.raw.person.team, item.raw.person.grade, item.raw.reason].filter(Boolean).join(' · ')"
        >
          <template
            v-if="multiple"
            #prepend
          >
            <VCheckboxBtn
              :model-value="selectedIds.includes(item.value)"
              tabindex="-1"
            />
          </template>
        </VListItem>
      </template>
    </VAutocomplete>
    <div
      v-if="notice"
      class="text-caption text-warning mt-1 d-flex ga-1"
    >
      <VIcon
        icon="ri-information-line"
        size="16"
      />
      <span>{{ notice }}</span>
    </div>
    <div
      v-for="p in unusable"
      :key="p.id"
      class="text-caption text-error mt-1"
    >
      {{ personName(p) }}: {{ blockedReason(p).toLowerCase() }}.
    </div>
  </div>
</template>

<style scoped>
.picker-filters {
  position: sticky;
  z-index: 1;
  top: 0;
  display: flex;
  gap: 8px;
  padding: 8px 12px;
  background: rgb(var(--v-theme-surface));
  border-bottom: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}

.picker-filters select {
  flex: 1 1 0;
  min-width: 0;
  padding: 6px 8px;
  font-size: 0.875rem;
  color: inherit;
  background: rgb(var(--v-theme-surface));
  border: 1px solid rgba(var(--v-border-color), 0.3);
  border-radius: 6px;
  appearance: auto;
  cursor: pointer;
}

.stack-label {
  display: block;
  margin-bottom: 6px;
  font-size: 0.75rem;
  font-weight: 600;
  color: rgba(var(--v-theme-on-surface), 0.7);
}
</style>
