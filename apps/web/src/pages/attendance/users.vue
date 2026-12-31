<script setup lang="ts">
import type { VForm } from 'vuetify/components/VForm'
import {
  attendanceCreatePasswordValidator,
  internalEmailValidator,
  maxCharsRule,
  requiredValidator,
  usernameAttendanceValidator,
} from '@core/utils/validators'
import type { AttendanceUser } from '@/api/attendance/auth'
import { type LocationItem, listLocations } from '@/api/attendance/locations'
import { listAllUnits } from '@/api/attendance/units'
import { createUser, deleteUser, listUsersWithTotal, updateUser } from '@/api/attendance/users'
import ChangePasswordDialog from '@/components/attendance/ChangePasswordDialog.vue'
import { formatApiError } from '@/utils/formatApiDetail'
import { useAutoClearAlerts } from '@/composables/useAutoClearAlert'
import { useBranding } from '@/composables/useBranding'

definePage({ meta: { action: 'manage', subject: 'User' } })

const passwordOpen = ref(false)
const pageSize = ref(40)
const pageSizeOptions = [10, 20, 40, 60, 100]
const SEARCH_DEBOUNCE_MS = 300

const { authStore, ensureAccess } = useAttendanceAdminGate()
const { brand, t } = useBranding()

const users = ref<AttendanceUser[]>([])
const totalCount = ref(0)
const page = ref(1)
const loading = ref(true)
const refreshing = ref(false)
const loadError = ref('')

useAutoClearAlerts(loadError)

const dialogOpen = ref(false)
const editingUser = ref<AttendanceUser | null>(null)

const form = reactive({
  username: '',
  email: '',
  password: '',
  full_name: '',
  role: 'admin' as string,
  is_active: true,
  location_ids: [] as string[],
  staff_unit_id: null as string | null,
  is_hr_reviewer: false,
  hr_can_review_own: false,
})

const { featureFlags } = useFeatureFlags()
const showStaffLink = computed(() => brand.value.key === 'cpa' && featureFlags.value.jobManagement)
const staffOptions = ref<{ title: string; value: string }[]>([])
const staffNames = computed(() => new Map(staffOptions.value.map(option => [option.value, option.title])))
const showHrSwitches = computed(() => showStaffLink.value && authStore.isSuperAdmin && form.role !== 'superadmin')

function linkedStaffLabel(u: AttendanceUser) {
  if (!u.staff_unit_id)
    return 'Not linked'

  return staffNames.value.get(u.staff_unit_id) ?? 'Linked (other team)'
}

function hrPayload() {
  if (!showHrSwitches.value)
    return {}

  return { is_hr_reviewer: form.is_hr_reviewer, hr_can_review_own: form.is_hr_reviewer && form.hr_can_review_own }
}

async function loadStaffOptions() {
  if (!showStaffLink.value)
    return
  try {
    const staff = await listAllUnits({ unit_type: 'staff' })

    staffOptions.value = staff.map(s => ({ title: `${s.full_name} (${s.code})`, value: s.id }))
  }
  catch {
    staffOptions.value = []
  }
}

const teamOptions = ref<LocationItem[]>([])
const saving = ref(false)
const saveError = ref('')
const searchQuery = ref('')
const showPassword = ref(false)

const deleteConfirmOpen = ref(false)
const deleteTarget = ref<AttendanceUser | null>(null)
const deleting = ref(false)
const deleteError = ref('')

const userFormRef = ref<VForm>()

const usernameRules = [requiredValidator, usernameAttendanceValidator] as const
const emailRules = [requiredValidator, internalEmailValidator] as const
const fullNameRules = [requiredValidator, maxCharsRule(255, 'Full name')] as const
const createPasswordRules = [requiredValidator, attendanceCreatePasswordValidator] as const
const editPasswordRules = [attendanceCreatePasswordValidator] as const

const totalPages = computed(() => Math.max(1, Math.ceil(totalCount.value / pageSize.value)))
const activeCount = computed(() => users.value.filter(u => u.is_active).length)

const pageSubtitle = computed(() => {
  if (loading.value && !refreshing.value)
    return 'Loading…'

  const total = totalCount.value
  let label = `${total} user${total === 1 ? '' : 's'} · ${activeCount.value} office login enabled on this page`
  if (totalPages.value > 1)
    label += ` · page ${page.value} of ${totalPages.value}`

  return label
})

const listCaption = computed(() => {
  if (loading.value || totalCount.value === 0)
    return ''

  const from = (page.value - 1) * pageSize.value + 1
  const to = from + users.value.length - 1

  if (totalCount.value <= pageSize.value)
    return `${totalCount.value} user${totalCount.value === 1 ? '' : 's'}`

  return `${from}–${to} of ${totalCount.value}`
})

const HR_FILTER = 'hr'
const roleFilter = ref('')
const officeLoginFilter = ref('')
const teamFilter = ref('')

// Admins only manage `user` accounts, so they get just the HR choice.
const roleFilterItems = computed(() => [
  { title: 'All roles', value: '' },
  ...(authStore.isSuperAdmin ? ['superadmin', 'admin', 'user'].map(role => ({ title: role, value: role })) : []),
  ...(showStaffLink.value ? [{ title: 'HR reviewer', value: HR_FILTER }] : []),
])

const showEmptyCreateCta = computed(() =>
  !searchQuery.value.trim() && !roleFilter.value && !officeLoginFilter.value && !teamFilter.value,
)

const officeLoginFilterItems = [
  { title: 'All office logins', value: '' },
  { title: 'Office login on', value: 'on' },
  { title: 'Office login off', value: 'off' },
]

const teamFilterItems = computed(() => [
  { title: 'All Teams', value: '' },
  ...teamOptions.value.map(team => ({
    title: team.name_en || team.name_zh || team.code || team.id,
    value: team.id,
  })),
])

function teamLabel(user: AttendanceUser) {
  if (user.role === 'superadmin')
    return 'All Teams'

  const names = (user.location_ids ?? [])
    .map(id => teamOptions.value.find(team => team.id === id))
    .map(team => team?.name_en || team?.name_zh || team?.code)
    .filter(Boolean)

  return names.join(', ') || '—'
}

const roleSelectItems = computed(() => {
  if (authStore.isSuperAdmin) {
    return [
      { title: 'user', value: 'user' },
      { title: 'admin', value: 'admin' },
      { title: 'superadmin', value: 'superadmin' },
    ]
  }

  return [{ title: 'user', value: 'user' }]
})

onMounted(async () => {
  if (!(await ensureAccess()))
    return
  watch(showStaffLink, () => loadStaffOptions())
  await Promise.all([
    loadUsers(),
    loadStaffOptions(),
    listLocations({ page_size: 200 }).then(rows => {
      teamOptions.value = rows
    }).catch(() => {
      teamOptions.value = []
    }),
  ])
})

async function loadUsers(isRefresh = false, resetPage = false) {
  const softRefresh = isRefresh === true

  if (resetPage)
    page.value = 1
  if (softRefresh)
    refreshing.value = true
  else
    loading.value = true
  loadError.value = ''
  try {
    const result = await listUsersWithTotal({
      search: searchQuery.value.trim() || undefined,
      role: roleFilter.value && roleFilter.value !== HR_FILTER ? roleFilter.value : undefined,
      is_hr_reviewer: roleFilter.value === HR_FILTER || undefined,
      is_active: officeLoginFilter.value === 'on' ? true : officeLoginFilter.value === 'off' ? false : undefined,
      location_id: teamFilter.value || undefined,
      page: page.value,
      page_size: pageSize.value,
    })

    users.value = result.items
    totalCount.value = result.total
  }
  catch (e) {
    console.error('Failed to load users', e)
    loadError.value = formatApiError(e, 'Failed to load accounts. Please try again.')
  }
  finally {
    loading.value = false
    refreshing.value = false
  }
}

const debouncedLoadUsers = useDebounceFn(() => loadUsers(true, true), SEARCH_DEBOUNCE_MS)

watch(searchQuery, () => {
  debouncedLoadUsers()
})

watch([roleFilter, officeLoginFilter, teamFilter], () => {
  loadUsers(true, true)
})

function onPageSizeChange() {
  page.value = 1
  loadUsers(true)
}

function closeEditDialog() {
  dialogOpen.value = false
  saveError.value = ''
}

function openCreate() {
  saveError.value = ''
  editingUser.value = null
  showPassword.value = false
  Object.assign(form, {
    username: '',
    email: '',
    password: '',
    full_name: '',
    role: authStore.isSuperAdmin ? 'admin' : 'user',
    is_active: true,
    location_ids: [],
    staff_unit_id: null,
    is_hr_reviewer: false,
    hr_can_review_own: false,
  })
  dialogOpen.value = true
  nextTick(() => userFormRef.value?.resetValidation())
}

function openEdit(u: AttendanceUser) {
  saveError.value = ''
  editingUser.value = u
  showPassword.value = false
  Object.assign(form, {
    username: u.username,
    email: u.email,
    password: '',
    full_name: u.full_name,
    role: u.role,
    is_active: u.is_active,
    location_ids: authStore.isSuperAdmin
      ? [...(u.location_ids ?? [])]
      : (u.location_ids ?? []).filter(id => teamOptions.value.some(team => team.id === id)),
    staff_unit_id: u.staff_unit_id ?? null,
    is_hr_reviewer: u.is_hr_reviewer ?? false,
    hr_can_review_own: u.hr_can_review_own ?? false,
  })
  dialogOpen.value = true
  nextTick(() => userFormRef.value?.resetValidation())
}

async function handleSave() {
  saveError.value = ''

  const validation = await userFormRef.value?.validate()
  if (validation && !validation.valid)
    return

  saving.value = true
  try {
    if (editingUser.value) {
      const updatePayload: {
        email: string
        full_name: string
        role: string
        is_active: boolean
        location_ids: string[]
        password?: string
        staff_unit_id?: string | null
        is_hr_reviewer?: boolean
        hr_can_review_own?: boolean
      } = {
        email: form.email.trim(),
        full_name: form.full_name.trim(),
        role: form.role,
        is_active: form.is_active,
        location_ids: form.role === 'superadmin' ? [] : [...form.location_ids],
        ...(showStaffLink.value ? { staff_unit_id: form.staff_unit_id || null } : {}),
        ...hrPayload(),
      }

      if (form.password.trim())
        updatePayload.password = form.password.trim()
      await updateUser(editingUser.value.id, updatePayload)
    }
    else {
      await createUser({
        username: form.username.trim(),
        email: form.email.trim(),
        password: form.password,
        full_name: form.full_name.trim(),
        role: form.role,
        location_ids: form.role === 'superadmin' ? [] : [...form.location_ids],
        ...(showStaffLink.value ? { staff_unit_id: form.staff_unit_id || null } : {}),
        ...hrPayload(),
      })
    }
    closeEditDialog()
    await loadUsers(true)
  }
  catch (e: unknown) {
    saveError.value = formatApiError(e, 'Could not save user')
  }
  finally {
    saving.value = false
  }
}

function openDeleteConfirm(u: AttendanceUser) {
  deleteError.value = ''
  deleteTarget.value = u
  deleteConfirmOpen.value = true
}

function closeDeleteConfirm() {
  deleteConfirmOpen.value = false
  deleteError.value = ''
  deleteTarget.value = null
}

async function confirmDelete() {
  if (!deleteTarget.value)
    return

  deleting.value = true
  deleteError.value = ''
  try {
    await deleteUser(deleteTarget.value.id)
    closeDeleteConfirm()
    await loadUsers(true)
  }
  catch (e: unknown) {
    deleteError.value = formatApiError(e, 'Could not delete user')
  }
  finally {
    deleting.value = false
  }
}

function roleColor(role: string) {
  if (role === 'superadmin')
    return 'error'

  return 'warning'
}

function roleLabel(role: string) {
  return role
}

const roleHint = computed(() => {
  const place = t('location')
  const places = t('locations')
  if (form.role === 'superadmin')
    return `Sees every ${place}. Can manage accounts, audit logs, and delete a ${place}. No ${place} assignment.`
  if (form.role === 'admin') {
    if (!featureFlags.value.officeScanBilling)
      return `admin for the ${places} below. Can use the shift board, manage staff, and manage user accounts in these ${places}. Cannot edit admin accounts, delete accounts, delete a ${place}, or open audit logs.`

    return `admin for the ${places} below. Can run and delete payroll, use the shift board, and manage user accounts in these ${places}. Cannot edit admin accounts, delete accounts, delete a ${place}, or open audit logs.`
  }
  if (!featureFlags.value.officeScanBilling)
    return `user for the ${places} below. Can fill timesheets and open job reports for these ${places}. Cannot manage staff, pay, or the shift board.`

  return `user for the ${places} below. Can handle ${t('students')}, attendance, QR, invoices, and receipts. Cannot see pay or the shift board.`
})

/** superadmin manages every account. admin manages user accounts only. */
function canManageUser(u: AttendanceUser) {
  if (authStore.isSuperAdmin)
    return true

  return authStore.user?.role === 'admin' && u.role === 'user' && !u.is_hr_reviewer
}

function canDeleteUser(u: AttendanceUser) {
  return authStore.isSuperAdmin && u.id !== authStore.user?.id
}
</script>

<template>
  <VContainer>
    <VRow
      class="mb-2"
      align="center"
    >
      <VCol
        cols="12"
        sm="8"
      >
        <div class="text-h5 font-weight-medium">
          Login accounts
        </div>
        <div class="text-body-2 text-medium-emphasis">
          {{ pageSubtitle }}
        </div>
        <div
          v-if="showStaffLink"
          class="text-body-2 text-medium-emphasis"
        >
          These accounts control office Username and Password sign-in. Staff PIN sign-in stays on the staff record. Each person's details are kept in
          <RouterLink :to="{ name: 'attendance-staff' }">Staff Management</RouterLink>.
        </div>
      </VCol>
      <VCol
        cols="12"
        sm="4"
        class="d-flex flex-wrap justify-sm-end gap-2"
      >
        <VBtn
          variant="tonal"
          color="primary"
          prepend-icon="ri-refresh-line"
          :loading="refreshing"
          @click="loadUsers(true)"
        >
          Refresh
        </VBtn>
        <VBtn
          color="primary"
          prepend-icon="ri-add-line"
          @click="openCreate"
        >
          Add account
        </VBtn>
      </VCol>
    </VRow>

    <VRow
      class="mb-4"
      align="center"
    >
      <VCol
        cols="12"
        sm="6"
      >
        <VTextField
          v-model="searchQuery"
          placeholder="Search username, name or email..."
          prepend-inner-icon="ri-search-line"
          density="compact"
          hide-details
          clearable
        />
      </VCol>
      <VCol
        v-if="roleFilterItems.length > 1"
        cols="12"
        sm="6"
        md="3"
      >
        <VSelect
          v-model="roleFilter"
          :items="roleFilterItems"
          label="Role"
          density="compact"
          hide-details
        />
      </VCol>
      <VCol
        cols="12"
        sm="6"
        md="3"
      >
        <VSelect
          v-model="officeLoginFilter"
          :items="officeLoginFilterItems"
          label="Office login"
          density="compact"
          hide-details
        />
      </VCol>
      <VCol
        cols="12"
        sm="6"
        md="3"
      >
        <VSelect
          v-model="teamFilter"
          :items="teamFilterItems"
          :label="t('Location')"
          density="compact"
          hide-details
        />
      </VCol>
      <VCol
        v-if="listCaption"
        cols="auto"
        class="ms-sm-auto"
      >
        <span class="text-caption text-medium-emphasis">{{ listCaption }}</span>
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
      <template #append>
        <VBtn
          variant="text"
          size="small"
          @click="loadUsers(true)"
        >
          Retry
        </VBtn>
      </template>
    </VAlert>

    <VAlert
      v-if="authStore.isAdmin && !authStore.isSuperAdmin"
      type="info"
      variant="tonal"
      density="compact"
      class="mb-4"
      icon="ri-information-line"
    >
      You can create and edit user accounts for your {{ t('locations') }}. admin and superadmin accounts stay with a superadmin. You cannot delete an account.
    </VAlert>

    <VCard :loading="loading && !refreshing">
      <VCardTitle class="d-flex align-center justify-space-between flex-wrap gap-2">
        <span>Users</span>
        <span
          v-if="listCaption"
          class="text-caption text-medium-emphasis"
        >
          {{ listCaption }}
        </span>
        <VBtn
          size="small"
          variant="tonal"
          class="ms-auto"
          prepend-icon="ri-lock-password-line"
          @click="passwordOpen = true"
        >
          Change my password
        </VBtn>
      </VCardTitle>
      <div class="users-table-scroll">
        <VTable class="users-table">
          <thead>
            <tr>
              <th>Username</th>
              <th>Full Name</th>
              <th>Email</th>
              <th>Role</th>
              <th>{{ t('Location') }}</th>
              <th v-if="showStaffLink">
                Linked staff
              </th>
              <th>Office login</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="u in users"
              :key="u.id"
              :class="{ 'user-row-inactive': !u.is_active }"
            >
              <td class="font-weight-medium">
                {{ u.username }}
              </td>
              <td>{{ u.full_name }}</td>
              <td>{{ u.email }}</td>
              <td>
                <VChip
                  :color="roleColor(u.role)"
                  size="small"
                  label
                >
                  {{ roleLabel(u.role) }}
                </VChip>
                <VChip
                  v-if="showStaffLink && u.is_hr_reviewer"
                  color="info"
                  size="small"
                  label
                  class="ms-1"
                >
                  HR
                </VChip>
              </td>
              <td>{{ teamLabel(u) }}</td>
              <td
                v-if="showStaffLink"
                :class="{ 'text-medium-emphasis': !u.staff_unit_id }"
              >
                {{ linkedStaffLabel(u) }}
              </td>
              <td>
                <VIcon
                  :icon="u.is_active ? 'ri-checkbox-circle-fill' : 'ri-close-circle-fill'"
                  :color="u.is_active ? 'success' : 'error'"
                />
                <span class="ms-1 text-caption">{{ u.is_active ? 'On' : 'Off' }}</span>
              </td>
              <td>
                <VBtn
                  v-if="canManageUser(u)"
                  icon
                  size="small"
                  variant="text"
                  title="Edit"
                  :aria-label="`Edit ${u.username}`"
                  @click="openEdit(u)"
                >
                  <VIcon icon="ri-edit-line" />
                </VBtn>
                <VBtn
                  v-if="canDeleteUser(u)"
                  icon
                  size="small"
                  variant="text"
                  color="error"
                  title="Delete"
                  :aria-label="`Delete ${u.username}`"
                  @click="openDeleteConfirm(u)"
                >
                  <VIcon icon="ri-delete-bin-line" />
                </VBtn>
              </td>
            </tr>
            <tr v-if="users.length === 0 && !loading && !loadError">
              <td
                :colspan="showStaffLink ? 8 : 7"
                class="text-center text-medium-emphasis py-6"
              >
                <template v-if="showEmptyCreateCta">
                  No accounts yet. Click <strong>Add account</strong> to create one.
                </template>
                <template v-else>
                  No users match your search.
                </template>
              </td>
            </tr>
          </tbody>
        </VTable>
      </div>
      <div
        v-if="!loading && users.length > 0"
        class="d-flex flex-wrap align-center justify-space-between gap-2 pa-4 pt-0"
      >
        <div class="d-flex align-center gap-2">
          <span class="text-caption text-medium-emphasis">
            Page {{ page }} of {{ totalPages }}
          </span>
          <VSelect
            v-model="pageSize"
            :items="pageSizeOptions"
            density="compact"
            variant="plain"
            hide-details
            style="max-width: 70px;"
            @update:model-value="onPageSizeChange"
          />
          <span class="text-caption text-medium-emphasis">per page</span>
        </div>
        <VPagination
          v-model="page"
          :length="totalPages"
          :total-visible="5"
          density="compact"
          size="small"
          @update:model-value="loadUsers(true)"
        />
      </div>
    </VCard>

    <AttendanceFormDialog
      v-model="dialogOpen"
      :title="editingUser ? 'Edit account' : 'Create account'"
      icon="ri-admin-line"
      :saving="saving"
      :error="saveError"
      @save="handleSave"
      @cancel="closeEditDialog"
      @clear-error="saveError = ''"
    >
      <VForm
        ref="userFormRef"
        @submit.prevent="handleSave"
      >
        <VTextField
          v-model="form.username"
          label="Username *"
          :disabled="!!editingUser"
          maxlength="100"
          :rules="usernameRules"
          density="compact"
          variant="outlined"
          class="mb-3"
        />
        <VTextField
          v-model="form.full_name"
          label="Full name *"
          maxlength="255"
          :rules="fullNameRules"
          density="compact"
          variant="outlined"
          class="mb-3"
        />
        <VTextField
          v-model="form.email"
          label="Email *"
          type="email"
          maxlength="255"
          :rules="emailRules"
          density="compact"
          variant="outlined"
          class="mb-3"
        />
        <VTextField
          v-model="form.password"
          :label="editingUser ? 'New Password (leave blank to keep current)' : 'Password *'"
          :type="showPassword ? 'text' : 'password'"
          autocomplete="new-password"
          maxlength="128"
          :rules="editingUser ? (form.password ? editPasswordRules : []) : createPasswordRules"
          density="compact"
          variant="outlined"
          class="mb-3"
        >
          <template #append-inner>
            <VIcon
              :icon="showPassword ? 'ri-eye-off-line' : 'ri-eye-line'"
              style="cursor: pointer"
              @click="showPassword = !showPassword"
            />
          </template>
        </VTextField>
        <VSelect
          v-model="form.role"
          :items="roleSelectItems"
          label="Role"
          :hint="roleHint"
          persistent-hint
          density="compact"
          variant="outlined"
          class="mb-3"
        />
        <VSelect
          v-if="form.role !== 'superadmin'"
          v-model="form.location_ids"
          :items="teamOptions"
          item-title="name_en"
          item-value="id"
          :label="t('Locations')"
          multiple
          chips
          closable-chips
          density="compact"
          variant="outlined"
          :hint="`Leave this empty and the account can sign in, but every page stays empty until a superadmin assigns a ${t('location')}.`"
          persistent-hint
          class="mb-3"
        />
        <VAutocomplete
          v-if="showStaffLink"
          v-model="form.staff_unit_id"
          :items="staffOptions"
          label="Linked staff"
          hint="The person in Staff Management linked to this account. They can fill timesheets with a staff PIN even if office login is off. Approving still needs office login."
          persistent-hint
          clearable
          density="compact"
          variant="outlined"
          class="mb-3"
        />
        <template v-if="showHrSwitches">
          <VSwitch
            v-model="form.is_hr_reviewer"
            label="HR reviewer"
            color="info"
            inset
            class="mb-1"
          />
          <div class="text-caption text-medium-emphasis mb-2">
            Can view and do HR review for every team's timesheets. Other pages stay limited to the teams above.
          </div>
          <VSwitch
            v-if="form.is_hr_reviewer"
            v-model="form.hr_can_review_own"
            label="Allow reviewing own timesheet"
            color="warning"
            inset
            class="mb-1"
          />
          <div
            v-if="form.is_hr_reviewer"
            class="text-caption text-medium-emphasis mb-2"
          >
            Self-reviews are marked in the timesheet history.
          </div>
        </template>
        <VSwitch
          v-if="editingUser"
          v-model="form.is_active"
          label="Login access enabled"
          color="success"
          inset
          class="mb-1"
        />
        <div
          v-if="editingUser"
          class="text-caption text-medium-emphasis mb-1"
        >
          Off stops office sign-in. Staff PIN, shifts, and staff-page timesheets still work.
        </div>
      </VForm>
    </AttendanceFormDialog>

    <AttendanceConfirmDialog
      v-model="deleteConfirmOpen"
      :title="`Delete ${deleteTarget?.username}?`"
      :loading="deleting"
      :error="deleteError"
      @confirm="confirmDelete"
      @cancel="closeDeleteConfirm"
      @clear-error="deleteError = ''"
    >
      <template v-if="deleteTarget">
        This will permanently remove the account
        <strong>{{ deleteTarget.username }}</strong> ({{ deleteTarget.full_name }}).
        This action cannot be undone.
      </template>
    </AttendanceConfirmDialog>
    <ChangePasswordDialog v-model="passwordOpen" />
  </VContainer>
</template>

<style scoped lang="scss">
.user-row-inactive {
  opacity: 0.55;
}

.users-table-scroll {
  overflow-x: auto;
  -webkit-overflow-scrolling: touch;
}
</style>
