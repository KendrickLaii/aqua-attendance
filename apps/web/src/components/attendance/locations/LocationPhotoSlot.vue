<script setup lang="ts">
import { uploadMedia } from '@/api/attendance/uploads'
import { useToast } from '@/composables/useToast'
import { formatApiError } from '@/utils/formatApiDetail'
import { useAuthenticatedMediaSrc } from '@/composables/useAuthenticatedMediaSrc'

const props = withDefaults(defineProps<{
  title: string
  hint?: string
  previewMaxHeight?: number
}>(), {
  hint: '',
  previewMaxHeight: 160,
})

const url = defineModel<string>('url', { required: true })
const previewError = defineModel<boolean>('previewError', { required: true })

const { show: showToast } = useToast()
const uploading = ref(false)
const fileInput = ref<HTMLInputElement | null>(null)
const showUrlField = ref(false)
const previewOpen = ref(false)
const dragOver = ref(false)

const previewSrc = useAuthenticatedMediaSrc(url)

const canPreview = computed(() => Boolean(url.value.trim()) && !previewError.value && Boolean(previewSrc.value))

watch(url, value => {
  if (!value.trim())
    previewOpen.value = false
})

function openPicker() {
  fileInput.value?.click()
}

function openPreview() {
  if (canPreview.value)
    previewOpen.value = true
}

async function uploadFile(file: File) {
  if (!file.type.startsWith('image/')) {
    showToast('Please choose a JPEG, PNG, WebP, or GIF image', 'error')

    return
  }

  uploading.value = true
  try {
    const result = await uploadMedia(file)

    url.value = result.url
    previewError.value = false
  }
  catch (error) {
    showToast(formatApiError(error, 'Upload failed'), 'error')
  }
  finally {
    uploading.value = false
  }
}

async function onFileChange(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]

  input.value = ''
  if (!file)
    return

  await uploadFile(file)
}

function onDragOver(event: DragEvent) {
  if (uploading.value)
    return
  event.preventDefault()
  dragOver.value = true
}

function onDragLeave() {
  dragOver.value = false
}

async function onDrop(event: DragEvent) {
  event.preventDefault()
  dragOver.value = false
  if (uploading.value)
    return
  const file = event.dataTransfer?.files?.[0]

  if (file)
    await uploadFile(file)
}

function clearPhoto() {
  url.value = ''
  previewError.value = false
  previewOpen.value = false
}
</script>

<template>
  <div>
    <div class="text-subtitle-2 mb-2">
      {{ props.title }}
      <span
        v-if="props.hint"
        class="text-caption text-medium-emphasis ms-1"
      >— {{ props.hint }}</span>
    </div>

    <input
      ref="fileInput"
      type="file"
      accept="image/jpeg,image/png,image/webp,image/gif"
      class="d-none"
      :aria-label="`Upload ${props.title}`"
      @change="onFileChange"
    >

    <div
      class="photo-slot rounded-lg border"
      :class="{
        'photo-slot--empty': !url.trim(),
        'photo-slot--drag': dragOver,
      }"
      @dragover="onDragOver"
      @dragleave="onDragLeave"
      @drop="onDrop"
    >
      <button
        v-if="canPreview"
        type="button"
        class="photo-slot__preview"
        :style="{ minHeight: `${props.previewMaxHeight}px` }"
        :aria-label="`Preview ${props.title}`"
        @click="openPreview"
      >
        <img
          :src="previewSrc"
          :alt="props.title"
          class="photo-slot__img"
          :style="{ maxHeight: `${props.previewMaxHeight - 16}px` }"
          @error="previewError = true"
        >
        <span class="photo-slot__zoom">
          <VIcon
            icon="ri-zoom-in-line"
            size="16"
          />
          Preview
        </span>
      </button>
      <div
        v-else-if="url.trim() && !previewError && !previewSrc"
        class="photo-slot__drop"
        :style="{ minHeight: `${props.previewMaxHeight}px` }"
      >
        <VProgressCircular
          indeterminate
          size="28"
          width="3"
        />
      </div>
      <div
        v-else-if="url.trim() && previewError"
        class="text-caption text-error pa-3"
      >
        <VIcon
          icon="ri-error-warning-line"
          size="14"
          class="me-1"
        />Cannot load image
      </div>
      <button
        v-else
        type="button"
        class="photo-slot__drop"
        :style="{ minHeight: `${props.previewMaxHeight}px` }"
        :disabled="uploading"
        @click="openPicker"
      >
        <VIcon
          icon="ri-upload-2-line"
          size="22"
          class="mb-1"
        />
        <span class="text-body-2">Click to upload</span>
        <span class="text-caption text-medium-emphasis">or drop an image · JPEG, PNG, WebP, GIF</span>
      </button>

      <div
        v-if="uploading"
        class="photo-slot__busy"
      >
        <VProgressCircular
          indeterminate
          size="28"
          width="3"
        />
      </div>
    </div>

    <div class="d-flex flex-wrap align-center gap-1 mt-2">
      <VBtn
        size="small"
        variant="tonal"
        prepend-icon="ri-upload-2-line"
        :loading="uploading"
        @click="openPicker"
      >
        {{ url.trim() ? 'Replace' : 'Upload' }}
      </VBtn>
      <VBtn
        v-if="canPreview"
        size="small"
        variant="text"
        prepend-icon="ri-zoom-in-line"
        @click="openPreview"
      >
        Preview
      </VBtn>
      <VBtn
        v-if="url.trim()"
        size="small"
        variant="text"
        color="error"
        prepend-icon="ri-delete-bin-line"
        :disabled="uploading"
        @click="clearPhoto"
      >
        Remove
      </VBtn>
      <VBtn
        size="small"
        variant="text"
        :prepend-icon="showUrlField ? 'ri-arrow-up-s-line' : 'ri-link'"
        @click="showUrlField = !showUrlField"
      >
        {{ showUrlField ? 'Hide URL' : 'Paste URL' }}
      </VBtn>
    </div>

    <VTextField
      v-if="showUrlField"
      v-model="url"
      class="mt-2"
      placeholder="https://… or /api/uploads/…"
      density="compact"
      hide-details
      @update:model-value="previewError = false"
    />

    <VDialog
      v-model="previewOpen"
      max-width="920"
    >
      <VCard>
        <VCardTitle class="d-flex align-center py-3">
          <span class="text-truncate">{{ props.title }}</span>
          <VSpacer />
          <VBtn
            icon="ri-close-line"
            variant="text"
            aria-label="Close preview"
            @click="previewOpen = false"
          />
        </VCardTitle>
        <VDivider />
        <VCardText class="preview-dialog__body">
          <img
            :src="previewSrc"
            :alt="props.title"
            class="preview-dialog__img"
          >
        </VCardText>
      </VCard>
    </VDialog>
  </div>
</template>

<style scoped>
.photo-slot {
  position: relative;
  overflow: hidden;
  background: rgba(var(--v-theme-on-surface), 0.03);
}

.photo-slot--empty {
  border-style: dashed;
}

.photo-slot--drag {
  outline: 2px solid rgb(var(--v-theme-primary));
  outline-offset: -2px;
}

.photo-slot__preview {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  padding: 8px;
  border: 0;
  background: transparent;
  cursor: zoom-in;
  position: relative;
}

.photo-slot__img {
  display: block;
  width: auto;
  max-width: 100%;
  object-fit: contain;
}

.photo-slot__zoom {
  position: absolute;
  right: 8px;
  bottom: 8px;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 8px;
  border-radius: 999px;
  background: rgba(var(--v-theme-surface), 0.92);
  color: rgb(var(--v-theme-on-surface));
  font-size: 12px;
  line-height: 20px;
}

.photo-slot__drop {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 2px;
  width: 100%;
  padding: 16px;
  border: 0;
  background: transparent;
  color: inherit;
  cursor: pointer;
}

.photo-slot__drop:disabled {
  opacity: 0.6;
  cursor: wait;
}

.photo-slot__busy {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(var(--v-theme-surface), 0.72);
}

.preview-dialog__body {
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(var(--v-theme-on-surface), 0.04);
}

.preview-dialog__img {
  display: block;
  max-width: 100%;
  max-height: 72vh;
  object-fit: contain;
}
</style>
