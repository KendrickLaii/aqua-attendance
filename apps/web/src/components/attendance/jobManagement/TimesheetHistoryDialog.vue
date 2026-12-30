<script setup lang="ts">
import { type TimesheetEvent, type TimesheetHistoryTarget, getEntryHistory, getPeriodHistory } from '@/api/attendance/timesheets'
import { formatApiError } from '@/utils/formatApiDetail'
import { dateTimeLabel, timesheetEventLabel } from '@/utils/timesheetDisplay'

const props = defineProps<{ target: TimesheetHistoryTarget | null }>()
const emit = defineEmits<{ close: [] }>()

const events = ref<TimesheetEvent[]>([])
const loading = ref(false)
const loadError = ref('')
const isPeriod = computed(() => !!props.target && 'dateFrom' in props.target)

watch(() => props.target, async target => {
  events.value = []
  loadError.value = ''
  if (!target)
    return
  loading.value = true
  try {
    const rows = 'entryId' in target
      ? await getEntryHistory(target.entryId)
      : await getPeriodHistory(target.dateFrom, target.dateTo, target.staffUnitId)

    if (props.target === target)
      events.value = rows
  }
  catch (e) {
    loadError.value = formatApiError(e, 'Could not load the history.')
  }
  finally {
    loading.value = false
  }
}, { immediate: true })
</script>

<template>
  <VDialog
    :model-value="!!target"
    max-width="640"
    scrollable
    @update:model-value="open => !open && emit('close')"
  >
    <VCard :loading="loading">
      <VCardItem>
        <VCardTitle>History</VCardTitle>
        <VCardSubtitle>{{ target?.title }} · Hong Kong time</VCardSubtitle>
      </VCardItem>
      <VCardText>
        <VAlert
          v-if="loadError"
          type="error"
          variant="tonal"
        >
          {{ loadError }}
        </VAlert>
        <p
          v-else-if="!loading && !events.length"
          class="text-medium-emphasis mb-0"
        >
          No history recorded yet. Actions taken before history was introduced are not listed.
        </p>
        <div
          v-for="event in events"
          :key="event.id"
          class="history-row"
        >
          <div class="d-flex flex-wrap align-center gap-2">
            <strong>{{ timesheetEventLabel(event.action) }}</strong>
            <span>by {{ event.actor_name }}</span>
            <VChip
              v-if="event.on_behalf"
              size="x-small"
              color="info"
            >
              On behalf
            </VChip>
            <VChip
              v-if="event.self_review"
              size="x-small"
              color="warning"
            >
              Self-review
            </VChip>
            <span class="text-caption text-medium-emphasis ms-auto">{{ dateTimeLabel(event.created_at) }}</span>
          </div>
          <div
            v-if="isPeriod"
            class="text-caption text-medium-emphasis"
          >
            {{ event.work_date }}<template v-if="event.summary">
              · {{ event.summary }}
            </template>
          </div>
          <div
            v-if="event.note"
            class="text-body-2 history-note"
          >
            {{ event.note }}
          </div>
          <div
            v-for="(pair, field) in event.changes ?? {}"
            :key="field"
            class="text-caption"
          >
            <span class="text-medium-emphasis">{{ field }}:</span>
            <template v-if="event.action === 'deleted'">
              {{ pair[0] ?? '—' }}
            </template>
            <template v-else>
              {{ pair[0] ?? '—' }} → {{ pair[1] ?? '—' }}
            </template>
          </div>
        </div>
      </VCardText>
      <VCardActions>
        <VSpacer />
        <VBtn @click="emit('close')">
          Close
        </VBtn>
      </VCardActions>
    </VCard>
  </VDialog>
</template>

<style scoped>
.history-row {
  padding-block: 10px;
  overflow-wrap: anywhere;
}

.history-row + .history-row {
  border-block-start: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}

.history-note {
  white-space: pre-line;
}
</style>
