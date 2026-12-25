<script setup lang="ts">
import type { TuitionInvoicePrintChoice, TuitionInvoicePrintLayout } from '@/utils/printTuitionInvoice'

const props = withDefaults(defineProps<{
  modelValue: boolean
  layout?: TuitionInvoicePrintLayout
}>(), {
  layout: 'drj',
})

const emit = defineEmits<{
  'update:modelValue': [value: boolean]
  'select': [choice: TuitionInvoicePrintChoice]
}>()

const open = computed({
  get: () => props.modelValue,
  set: value => emit('update:modelValue', value),
})

const firmLabel = computed(() => {
  if (props.layout === 'abc')
    return 'ABC'
  if (props.layout === 'ecpa')
    return 'E.CPA'

  return 'DRJ'
})

// Emit synchronously: the parent opens the print window inside this click.
function choose(choice: TuitionInvoicePrintChoice) {
  open.value = false
  emit('select', choice)
}
</script>

<template>
  <VDialog
    v-model="open"
    max-width="440"
  >
    <VCard>
      <VCardTitle class="text-h6 py-4">
        Print version
      </VCardTitle>
      <VDivider />
      <VCardText class="pa-4 d-flex flex-column gap-3">
        <VBtn
          variant="flat"
          color="primary"
          block
          prepend-icon="ri-printer-line"
          @click="choose({ layout, version: 'full' })"
        >
          {{ firmLabel }} · Version 1 · Full
        </VBtn>
        <VBtn
          variant="outlined"
          color="primary"
          block
          prepend-icon="ri-printer-line"
          @click="choose({ layout, version: 'detailed' })"
        >
          {{ firmLabel }} · Version 2 · With price &amp; qty
        </VBtn>
      </VCardText>
      <VDivider />
      <DialogFooter>
        <VBtn
          variant="outlined"
          color="primary"
          @click="open = false"
        >
          Cancel
        </VBtn>
      </DialogFooter>
    </VCard>
  </VDialog>
</template>
