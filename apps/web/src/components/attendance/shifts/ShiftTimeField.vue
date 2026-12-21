<script setup lang="ts">
import { lockHhmmInput, normalizeHhmm, paintHhmmInput } from '@/utils/shiftDisplay'

const props = withDefaults(defineProps<{
  modelValue: string
  label: string
  hint?: string
  errorMessages?: string
  density?: 'default' | 'comfortable' | 'compact'
}>(), {
  hint: 'HH:mm, e.g. 18:00',
  errorMessages: '',
  density: 'comfortable',
})

const emit = defineEmits<{
  'update:modelValue': [value: string]
}>()

const hours = Array.from({ length: 24 }, (_, hour) => String(hour).padStart(2, '0'))
const minutes = Array.from({ length: 60 }, (_, minute) => String(minute).padStart(2, '0'))

const hour = ref('09')
const minute = ref('00')
let pickerWrite = false

function syncParts(value: string) {
  const parsed = normalizeHhmm(value)

  hour.value = parsed ? parsed.slice(0, 2) : '09'
  minute.value = parsed ? parsed.slice(3, 5) : '00'
}

watch(() => props.modelValue, syncParts, { immediate: true })

function writeValue(value: string, target: EventTarget | null) {
  emit('update:modelValue', value)
  paintHhmmInput(target, value)
}

function onInput(value: string | null) {
  const locked = lockHhmmInput(value ?? '')
  const target = document.activeElement

  writeValue(locked, target)
  nextTick(() => writeValue(locked, target))
}

function onBlur(event: FocusEvent) {
  const nextFocus = event.relatedTarget
  if (pickerWrite || (nextFocus instanceof Element && nextFocus.closest('.shift-time-menu')))
    return

  const target = event.target
  const raw = target instanceof HTMLInputElement ? target.value : props.modelValue
  const padded = normalizeHhmm(lockHhmmInput(raw)) ?? lockHhmmInput(raw)
  const write = () => writeValue(padded, target)

  // Vuetify writes the raw field value again on blur, after this handler.
  write()
  nextTick(() => {
    write()
    setTimeout(write, 0)
  })
}

function applyParts() {
  pickerWrite = true
  emit('update:modelValue', `${hour.value}:${minute.value}`)
  setTimeout(() => {
    pickerWrite = false
  }, 0)
}
</script>

<template>
  <VTextField
    :model-value="modelValue"
    :label="label"
    placeholder="HH:mm"
    :hint="hint"
    persistent-hint
    :density="density"
    autocomplete="off"
    maxlength="5"
    inputmode="numeric"
    :error-messages="errorMessages"
    @update:model-value="onInput"
    @blur="onBlur"
  >
    <template #append-inner>
      <VMenu
        :close-on-content-click="false"
        location="bottom end"
      >
        <template #activator="{ props: menuProps }">
          <VBtn
            v-bind="menuProps"
            icon="ri-time-line"
            variant="text"
            size="small"
            density="compact"
            aria-label="Choose time"
            @mousedown.prevent
          />
        </template>
        <VCard
          min-width="220"
          class="shift-time-menu pa-3"
        >
          <div class="d-flex gap-2">
            <VSelect
              v-model="hour"
              :items="hours"
              label="Hour"
              density="compact"
              hide-details
              @update:model-value="applyParts"
            />
            <VSelect
              v-model="minute"
              :items="minutes"
              label="Minute"
              density="compact"
              hide-details
              @update:model-value="applyParts"
            />
          </div>
        </VCard>
      </VMenu>
    </template>
  </VTextField>
</template>
