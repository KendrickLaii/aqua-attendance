<script setup lang="ts">
import {
  type JobListItem,
  type JobListKey,
  createJobListItem,
  deleteJobListItem,
  listJobListItems,
  updateJobListItem,
} from '@/api/attendance/jobLists'
import { getJobSettings, saveJobSettings } from '@/api/attendance/timesheets'
import { useAutoClearAlerts } from '@/composables/useAutoClearAlert'
import { formatApiError } from '@/utils/formatApiDetail'

definePage({ meta: { action: 'manage', subject: 'JobAdmin' } })

const LISTS: { key: JobListKey; title: string; hint: string }[] = [
  { key: 'category', title: 'Time Category', hint: 'Time categories. Chargeable ones need an Engagement / Activity ID. 工時類別，可收費類別必須揀 Engagement。' },
  { key: 'activity', title: 'Non-Chargeable Activity', hint: 'Non-chargeable and leave codes, each under a Time Category. 非收費及假期代碼，每個屬於一個類別。' },
  { key: 'role', title: 'Role on Engagement', hint: 'Role on a timesheet line. 工時行上的審計角色。' },
  { key: 'phase', title: 'Audit Phase (AFRC)', hint: 'Audit phases from AFRC Annex D. 審計階段。' },
  { key: 'grade', title: 'Firm Grade', hint: 'Firm grades for staff. Grades that manage a team see and fill in timesheets for their own team. 員工職級；可管理 Team 的職級可以查看及代填同 Team 工時。' },
  { key: 'location', title: 'Work Location', hint: 'Where the work was done. 工作地點。' },
  { key: 'hr_status', title: 'HR / Admin Status', hint: 'Names of the statuses used on HR Review. HR Review 使用的狀態名稱。' },
]

const { authStore, ensureAccess } = useAttendanceAdminGate()
const toast = useToast()

const tab = ref<JobListKey>('category')
const items = ref<JobListItem[]>([])
const loading = ref(true)
const loadError = ref('')

useAutoClearAlerts(loadError)

const current = computed(() => LISTS.find(l => l.key === tab.value)!)
const rows = computed(() => items.value.filter(i => i.list_key === tab.value))
const categories = computed(() => items.value.filter(i => i.list_key === 'category'))
const categoryOptions = computed(() => categories.value.map(c => ({ title: c.label, value: c.id })))

function countFor(key: JobListKey) {
  return items.value.filter(i => i.list_key === key).length
}

function categoryLabel(id: string | null) {
  return categories.value.find(c => c.id === id)?.label ?? '—'
}

onMounted(async () => {
  if (!(await ensureAccess()))
    return
  await Promise.all([loadAll(), loadFirmName()])
})

const firmName = ref('')
const savingFirm = ref(false)

async function loadFirmName() {
  try {
    firmName.value = (await getJobSettings()).firm_name
  }
  catch (e) {
    loadError.value = formatApiError(e, 'Failed to load the firm name.')
  }
}

async function saveFirmName() {
  savingFirm.value = true
  try {
    firmName.value = (await saveJobSettings({ firm_name: firmName.value.trim() })).firm_name
    toast.show('Firm name saved')
  }
  catch (e) {
    loadError.value = formatApiError(e, 'Could not save the firm name.')
  }
  finally {
    savingFirm.value = false
  }
}

async function loadAll() {
  loading.value = true
  loadError.value = ''
  try {
    items.value = await listJobListItems({ include_inactive: true })
  }
  catch (e) {
    loadError.value = formatApiError(e, 'Failed to load lists.')
  }
  finally {
    loading.value = false
  }
}

const dialogOpen = ref(false)
const editing = ref<JobListItem | null>(null)
const saving = ref(false)
const saveError = ref('')

const form = reactive({
  label: '',
  code: '',
  parent_id: null as string | null,
  is_chargeable: false,
  can_supervise: false,
  sort_order: 0,
  is_active: true,
})

const builtIn = computed(() => !!editing.value?.system_key)

function openCreate() {
  editing.value = null
  saveError.value = ''
  Object.assign(form, {
    label: '',
    code: '',
    parent_id: null,
    is_chargeable: false,
    can_supervise: false,
    sort_order: rows.value.length,
    is_active: true,
  })
  dialogOpen.value = true
}

function openEdit(item: JobListItem) {
  editing.value = item
  saveError.value = ''
  Object.assign(form, {
    label: item.label,
    code: item.code ?? '',
    parent_id: item.parent_id,
    is_chargeable: item.is_chargeable,
    can_supervise: item.can_supervise,
    sort_order: item.sort_order,
    is_active: item.is_active,
  })
  dialogOpen.value = true
}

async function save() {
  saving.value = true
  saveError.value = ''

  const isActivity = tab.value === 'activity'

  const body = {
    label: form.label.trim(),
    sort_order: Number(form.sort_order) || 0,
    ...(isActivity ? { code: form.code.trim() || null } : {}),
    ...(isActivity && !builtIn.value ? { parent_id: form.parent_id } : {}),
    ...(tab.value === 'category' && !builtIn.value ? { is_chargeable: form.is_chargeable } : {}),
    ...(tab.value === 'grade' ? { can_supervise: form.can_supervise } : {}),
    ...(!builtIn.value ? { is_active: form.is_active } : {}),
  }

  try {
    if (editing.value)
      await updateJobListItem(editing.value.id, body)
    else
      await createJobListItem({ list_key: tab.value, ...body })
    dialogOpen.value = false
    toast.show(`"${body.label}" saved`)
    await loadAll()
  }
  catch (e) {
    saveError.value = formatApiError(e, 'Could not save.')
  }
  finally {
    saving.value = false
  }
}

const deleteTarget = ref<JobListItem | null>(null)
const deleteOpen = ref(false)
const deleting = ref(false)
const deleteError = ref('')

function askDelete(item: JobListItem) {
  deleteTarget.value = item
  deleteError.value = ''
  deleteOpen.value = true
}

async function confirmDelete() {
  if (!deleteTarget.value)
    return
  deleting.value = true
  deleteError.value = ''
  try {
    await deleteJobListItem(deleteTarget.value.id)
    deleteOpen.value = false
    toast.show(`"${deleteTarget.value.label}" deleted`)
    await loadAll()
  }
  catch (e) {
    deleteError.value = formatApiError(e, 'Could not delete.')
  }
  finally {
    deleting.value = false
  }
}
</script>

<template>
  <VContainer>
    <VRow
      class="mb-2"
      align="center"
    >
      <VCol>
        <div class="text-h5 font-weight-medium">
          Reference Lists
        </div>
        <div class="text-body-2 text-medium-emphasis">
          Dropdown values for timesheets and jobs, shared by every Team. Built-in items can be renamed but not removed. 所有 Team 共用；內置項目只可改名。
        </div>
      </VCol>
      <VCol cols="auto">
        <VBtn
          variant="tonal"
          prepend-icon="ri-refresh-line"
          :loading="loading"
          @click="loadAll"
        >
          Refresh
        </VBtn>
      </VCol>
    </VRow>

    <VAlert
      v-if="loadError"
      type="error"
      variant="tonal"
      class="mb-4"
      closable
      @click:close="loadError = ''"
    >
      {{ loadError }}
    </VAlert>

    <VCard class="pa-4 mb-4">
      <div class="d-flex flex-wrap align-start gap-3">
        <VTextField
          v-model="firmName"
          label="Firm name"
          maxlength="255"
          density="compact"
          :readonly="!authStore.isSuperAdmin"
          :hint="authStore.isSuperAdmin ? 'Printed in the declaration on the Summary Dashboard.' : 'Printed in the declaration on the Summary Dashboard. Only a superadmin can change it.'"
          persistent-hint
          style="max-width: 480px;"
        />
        <VBtn
          v-if="authStore.isSuperAdmin"
          :loading="savingFirm"
          @click="saveFirmName"
        >
          Save
        </VBtn>
      </div>
    </VCard>

    <VCard>
      <VTabs
        v-model="tab"
        show-arrows
      >
        <VTab
          v-for="list in LISTS"
          :key="list.key"
          :value="list.key"
        >
          {{ list.title }}
          <VChip
            size="x-small"
            class="ms-2"
          >
            {{ countFor(list.key) }}
          </VChip>
        </VTab>
      </VTabs>
      <VDivider />
      <VCardItem>
        <div class="d-flex align-center">
          <div class="text-body-2 text-medium-emphasis">
            {{ current.hint }}
          </div>
          <VSpacer />
          <VBtn
            v-if="tab !== 'hr_status'"
            color="primary"
            size="small"
            prepend-icon="ri-add-line"
            @click="openCreate"
          >
            Add
          </VBtn>
        </div>
      </VCardItem>
      <VDivider />

      <div
        v-if="loading"
        class="text-center py-12"
      >
        <VProgressCircular
          indeterminate
          color="primary"
          size="48"
        />
      </div>
      <VTable
        v-else
        class="jm-data"
        density="comfortable"
      >
        <thead>
          <tr>
            <th class="col-status">
              Status
            </th>
            <th v-if="tab === 'activity'">
              Code
            </th>
            <th>Name</th>
            <th v-if="tab === 'activity'">
              Category
            </th>
            <th v-if="tab === 'category'">
              Chargeable
            </th>
            <th v-if="tab === 'grade'">
              Manages team
            </th>
            <th class="text-end">
              Order
            </th>
            <th class="text-end" />
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="item in rows"
            :key="item.id"
            :class="{ 'text-disabled': !item.is_active }"
          >
            <td class="col-status">
              <VChip
                size="small"
                :color="item.is_active ? 'success' : undefined"
              >
                {{ item.is_active ? 'Active' : 'Inactive' }}
              </VChip>
            </td>
            <td
              v-if="tab === 'activity'"
              class="font-weight-medium"
            >
              {{ item.code }}
            </td>
            <td>
              {{ item.label }}
              <VChip
                v-if="item.system_key"
                size="x-small"
                variant="outlined"
                class="ms-2"
              >
                Built-in
              </VChip>
            </td>
            <td v-if="tab === 'activity'">
              {{ categoryLabel(item.parent_id) }}
            </td>
            <td v-if="tab === 'category'">
              <VIcon
                v-if="item.is_chargeable"
                icon="ri-check-line"
                color="success"
              />
            </td>
            <td v-if="tab === 'grade'">
              <VIcon
                v-if="item.can_supervise"
                icon="ri-check-line"
                color="success"
              />
            </td>
            <td class="text-end">
              {{ item.sort_order }}
            </td>
            <td class="text-end text-no-wrap">
              <VBtn
                icon="ri-pencil-line"
                variant="text"
                size="small"
                aria-label="Edit"
                @click="openEdit(item)"
              />
              <VBtn
                v-if="!item.system_key"
                icon="ri-delete-bin-line"
                variant="text"
                size="small"
                color="error"
                aria-label="Delete"
                @click="askDelete(item)"
              />
            </td>
          </tr>
          <tr v-if="!rows.length">
            <td
              colspan="7"
              class="text-center text-medium-emphasis py-8"
            >
              No items yet
            </td>
          </tr>
        </tbody>
      </VTable>
    </VCard>

    <AttendanceFormDialog
      v-model="dialogOpen"
      :title="editing ? `Edit ${current.title.toLowerCase()} item` : `Add to ${current.title}`"
      :saving="saving"
      :error="saveError"
      :save-label="editing ? 'Save' : 'Add'"
      :save-icon="editing ? 'ri-save-line' : 'ri-add-line'"
      @save="save"
      @clear-error="saveError = ''"
    >
      <VRow>
        <VCol
          v-if="tab === 'activity'"
          cols="12"
          sm="4"
        >
          <VTextField
            v-model="form.code"
            label="Code"
            placeholder="NC-CPD"
          />
        </VCol>
        <VCol
          cols="12"
          :sm="tab === 'activity' ? 8 : 12"
        >
          <VTextField
            v-model="form.label"
            label="Name"
          />
        </VCol>
        <VCol
          v-if="tab === 'activity'"
          cols="12"
        >
          <VSelect
            v-model="form.parent_id"
            :items="categoryOptions"
            label="Category"
            :disabled="builtIn"
          />
        </VCol>
        <VCol
          cols="12"
          sm="6"
        >
          <VTextField
            v-model.number="form.sort_order"
            type="number"
            min="0"
            label="Order"
          />
        </VCol>
        <VCol
          v-if="tab === 'category'"
          cols="12"
          sm="6"
        >
          <VSwitch
            v-model="form.is_chargeable"
            label="Chargeable"
            color="primary"
            :disabled="builtIn"
          />
        </VCol>
        <VCol
          v-if="tab === 'grade'"
          cols="12"
          sm="6"
        >
          <VSwitch
            v-model="form.can_supervise"
            label="Manages team"
            color="primary"
            hint="Staff with this grade see and fill in timesheets for their own team."
            persistent-hint
          />
        </VCol>
        <VCol cols="12">
          <VSwitch
            v-model="form.is_active"
            label="Active"
            color="primary"
            :disabled="builtIn"
          />
          <div
            v-if="builtIn"
            class="text-caption text-medium-emphasis mt-1"
          >
            Built-in item: only the name, code and order can change.
          </div>
        </VCol>
      </VRow>
    </AttendanceFormDialog>

    <AttendanceConfirmDialog
      v-model="deleteOpen"
      :title="`Delete ${deleteTarget?.label ?? 'item'}?`"
      :loading="deleting"
      :error="deleteError"
      @confirm="confirmDelete"
      @cancel="deleteOpen = false"
      @clear-error="deleteError = ''"
    >
      This removes it from the dropdown. Turn it off instead if old records still use it.
    </AttendanceConfirmDialog>
  </VContainer>
</template>

<style scoped lang="scss">
@use "@/components/attendance/jobManagement/job-tables.scss";
</style>
