<script setup lang="ts">
import { commitClientImport, previewClientImport } from '@/api/attendance/clientImport'
import type { ClientImportResult } from '@/api/attendance/clientImport'
import { formatApiError } from '@/utils/formatApiDetail'

const emit = defineEmits<{
  imported: []
}>()

const open = defineModel<boolean>({ default: false })

const file = ref<File | null>(null)
const preview = ref<ClientImportResult | null>(null)
const loading = ref(false)
const committing = ref(false)
const errorMessage = ref('')
const doneMessage = ref('')

const summary = computed(() => {
  if (!preview.value)
    return ''
  const result = preview.value

  return `${result.created} new · ${result.updated} updated · ${result.skipped} skipped · ${result.warnings} warnings · ${result.errors} errors`
})

const issueRows = computed(() =>
  (preview.value?.issues ?? []).map((issue, index) => ({ ...issue, id: index })),
)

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
})

function reset() {
  file.value = null
  preview.value = null
  loading.value = false
  committing.value = false
  errorMessage.value = ''
  doneMessage.value = ''
}

function onFileChange(event: Event) {
  const input = event.target as HTMLInputElement

  file.value = input.files?.[0] ?? null
}

async function runPreview() {
  if (!file.value)
    return
  loading.value = true
  errorMessage.value = ''
  doneMessage.value = ''
  try {
    preview.value = await previewClientImport(file.value)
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

    preview.value = result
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
    max-width="900"
  >
    <VCard title="Import clients">
      <VCardText>
        <p class="text-body-2 mb-4">
          Upload the DRJ customer list (.xlsx). New clients are registered at DRJ and can be scanned at DRJA and DRJ.
          An existing client code updates the name, telephone, and address. Balance is not imported.
        </p>
        <input
          type="file"
          accept=".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
          @change="onFileChange"
        >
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
          <div class="text-body-2 mb-2">
            {{ summary }}
          </div>
          <VDataTable
            v-if="preview.issues.length"
            :headers="issueHeaders"
            :items="issueRows"
            item-value="id"
            density="compact"
            :items-per-page="10"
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
              {{ item.will_import ? 'Yes' : 'No' }}
            </template>
          </VDataTable>
          <div
            v-else
            class="text-body-2 text-medium-emphasis"
          >
            No warnings or errors.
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
