<script setup lang="ts">
import { commitClientImport, previewClientImport } from '@/api/attendance/clientImport'
import type { ClientImportResult } from '@/api/attendance/clientImport'
import { formatApiError } from '@/utils/formatApiDetail'

const emit = defineEmits<{
  imported: []
}>()

const open = defineModel<boolean>({ default: false })

type IssueFilter = 'all' | 'error' | 'warning'

const file = ref<File | null>(null)
const preview = ref<ClientImportResult | null>(null)
const loading = ref(false)
const committing = ref(false)
const errorMessage = ref('')
const doneMessage = ref('')
const issueFilter = ref<IssueFilter>('all')
const tablePage = ref(1)

const issueRows = computed(() =>
  (preview.value?.issues ?? []).map((issue, index) => ({ ...issue, id: index })),
)

const filteredIssues = computed(() => {
  if (issueFilter.value === 'all')
    return issueRows.value

  return issueRows.value.filter(issue => issue.level === issueFilter.value)
})

const outcomeStats = computed(() => {
  const result = preview.value
  if (!result)
    return []

  return [
    { label: 'New clients', hint: 'Not in the system yet', value: result.created },
    { label: 'Updated', hint: 'Same customer ID, details replaced', value: result.updated },
    { label: 'Skipped', hint: 'Not imported', value: result.skipped },
  ]
})

const filterOptions = computed(() => {
  const result = preview.value

  return [
    { value: 'all' as const, label: 'All issues', count: issueRows.value.length, color: 'primary' },
    { value: 'error' as const, label: 'Errors', count: result?.errors ?? 0, color: 'error' },
    { value: 'warning' as const, label: 'Warnings', count: result?.warnings ?? 0, color: 'warning' },
  ]
})

const emptyFilterText = computed(() => {
  if (issueFilter.value === 'error')
    return 'No errors.'
  if (issueFilter.value === 'warning')
    return 'No warnings.'

  return 'No warnings or errors.'
})

const issueHeaders = [
  { title: 'Row', key: 'excel_row', width: 70 },
  { title: 'Level', key: 'level', width: 90 },
  { title: 'Code', key: 'code' },
  { title: 'Name', key: 'name' },
  { title: 'Message', key: 'message' },
  { title: 'Import', key: 'will_import', width: 90 },
]

watch(open, isOpen => {
  if (!isOpen)
    reset()
})

watch(file, () => {
  preview.value = null
  doneMessage.value = ''
  errorMessage.value = ''
  issueFilter.value = 'all'
  tablePage.value = 1
})

watch(issueFilter, () => {
  tablePage.value = 1
})

function reset() {
  file.value = null
  preview.value = null
  loading.value = false
  committing.value = false
  errorMessage.value = ''
  doneMessage.value = ''
  issueFilter.value = 'all'
  tablePage.value = 1
}

function showPreview(result: ClientImportResult) {
  preview.value = result
  issueFilter.value = result.errors > 0 ? 'error' : 'all'
  tablePage.value = 1
}

async function runPreview() {
  if (!file.value)
    return
  loading.value = true
  errorMessage.value = ''
  doneMessage.value = ''
  try {
    showPreview(await previewClientImport(file.value))
  }
  catch (error) {
    preview.value = null
    errorMessage.value = formatApiError(error, 'Could not read this customer list.')
  }
  finally {
    loading.value = false
  }
}

async function runCommit() {
  if (!file.value || !preview.value)
    return
  committing.value = true
  errorMessage.value = ''
  try {
    const result = await commitClientImport(file.value)

    showPreview(result)
    doneMessage.value = `Imported ${result.created} new and updated ${result.updated}.`
    emit('imported')
  }
  catch (error) {
    errorMessage.value = formatApiError(error, 'Import failed. No clients were saved from this attempt.')
  }
  finally {
    committing.value = false
  }
}
</script>

<template>
  <VDialog
    v-model="open"
    max-width="960"
  >
    <VCard title="Import clients">
      <VCardText>
        <p class="text-body-2 mb-4">
          Upload the DRJ customer list (.xlsx). New clients are registered at DRJ and can be scanned at DRJA and DRJ.
          An existing client code updates the name, telephone, and address. Balance is not imported.
        </p>
        <VFileInput
          v-model="file"
          accept=".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
          label="Customer list"
          prepend-icon="ri-file-excel-2-line"
          density="compact"
          hide-details
          clearable
        />
        <VAlert
          v-if="errorMessage"
          type="error"
          variant="tonal"
          class="mt-4"
          :text="errorMessage"
        />
        <VAlert
          v-if="doneMessage"
          type="success"
          variant="tonal"
          class="mt-4"
          :text="doneMessage"
        />
        <div
          v-if="preview"
          class="mt-4"
        >
          <div class="d-flex flex-wrap gap-6 mb-4">
            <div
              v-for="stat in outcomeStats"
              :key="stat.label"
            >
              <div class="text-h6">
                {{ stat.value }}
              </div>
              <div class="text-caption text-medium-emphasis">
                {{ stat.label }}
              </div>
              <div class="text-caption text-medium-emphasis">
                {{ stat.hint }}
              </div>
            </div>
          </div>
          <div
            class="d-flex flex-wrap gap-2 mb-3"
            role="group"
            aria-label="Filter preview issues"
          >
            <VBtn
              v-for="option in filterOptions"
              :key="option.value"
              size="small"
              :variant="issueFilter === option.value ? 'flat' : 'outlined'"
              :color="option.color"
              @click="issueFilter = option.value"
            >
              {{ option.label }}
              {{ option.count }}
            </VBtn>
          </div>
          <p class="text-caption text-medium-emphasis mb-3">
            All issues counts problem rows, not clients. Warnings are names cut off at 39 characters.
            Errors are a customer ID or telephone that looks wrong. Those rows are still imported.
          </p>
          <VDataTable
            v-if="filteredIssues.length"
            v-model:page="tablePage"
            :headers="issueHeaders"
            :items="filteredIssues"
            item-value="id"
            density="compact"
            :items-per-page="10"
            :items-per-page-options="[10, 25, 50]"
          >
            <template #item.level="{ item }">
              <VChip
                :color="item.level === 'error' ? 'error' : 'warning'"
                size="small"
                label
              >
                {{ item.level }}
              </VChip>
            </template>
            <template #item.will_import="{ item }">
              <VChip
                :color="item.will_import ? 'success' : 'error'"
                size="small"
                variant="tonal"
                label
              >
                {{ item.will_import ? 'Yes' : 'No' }}
              </VChip>
            </template>
          </VDataTable>
          <div
            v-else
            class="text-body-2 text-medium-emphasis"
          >
            {{ emptyFilterText }}
          </div>
        </div>
      </VCardText>
      <VDivider />
      <VCardActions>
        <VSpacer />
        <VBtn
          variant="text"
          @click="open = false"
        >
          Close
        </VBtn>
        <VBtn
          variant="tonal"
          :disabled="!file"
          :loading="loading"
          @click="runPreview"
        >
          Preview
        </VBtn>
        <VBtn
          color="primary"
          :disabled="!preview || !!doneMessage"
          :loading="committing"
          @click="runCommit"
        >
          Import
        </VBtn>
      </VCardActions>
    </VCard>
  </VDialog>
</template>
