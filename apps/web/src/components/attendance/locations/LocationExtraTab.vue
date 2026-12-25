<script setup lang="ts">
import { useBranding } from '@/composables/useBranding'

export interface LocationExtraForm {
  notes: string
  details_json: string
}

defineProps<{
  form: LocationExtraForm
}>()

const { brand } = useBranding()
</script>

<template>
  <VRow class="mt-1">
    <VCol cols="12">
      <VTextarea
        v-model="form.notes"
        label="Notes"
        rows="3"
        prepend-inner-icon="ri-sticky-note-line"
      />
    </VCol>
    <VCol cols="12">
      <p
        v-if="brand.key === 'cpa'"
        class="text-caption text-medium-emphasis mb-2"
      >
        The DRJ, ABC, and E.CPA print buttons each read that firm's Team. DRJ and ABC print bank_invoice the same way. An old invoice_payment value still prints until it is renamed. Wrap words in **double asterisks** to print them bold. ABC also reads letterhead_name, letterhead_address, letterhead_contact, and invoice_signatory. E.CPA reads letterhead_address, letterhead_contact, invoice_signatory, invoice_beneficiary, invoice_account_no, invoice_fps_id, invoice_bank_name, invoice_branch_address, invoice_bank_code, and invoice_swift. Attn is the client's Contact person name. The address line is the client's Address.
      </p>
      <VTextarea
        v-model="form.details_json"
        label="Extra Details (JSON)"
        rows="4"
        hint="Free-form key/value pairs. Example: {&quot;floor&quot;:&quot;2F&quot;,&quot;room&quot;:&quot;A-01&quot;}"
        persistent-hint
        prepend-inner-icon="ri-code-line"
        :rules="[v => {
          if (!v.trim()) return true; try { JSON.parse(v); return true }
          catch { return 'Invalid JSON' }
        }]"
      />
    </VCol>
  </VRow>
</template>
