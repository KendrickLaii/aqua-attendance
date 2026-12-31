<script setup lang="ts">
import { useAbility } from '@casl/vue'
import { useAttendanceAuthStore } from '@/stores/useAttendanceAuthStore'
import HelpBubble from '@/components/attendance/HelpBubble.vue'
import { attendanceRoleToCaslRules } from '@/utils/attendanceCasl'
import { formatApiError } from '@/utils/formatApiDetail'
import { useAutoClearAlerts } from '@/composables/useAutoClearAlert'
import { loadBranding, useBranding } from '@/composables/useBranding'

definePage({
  meta: {
    public: true,
    layout: 'blank',
  },
})

const authStore = useAttendanceAuthStore()
const router = useRouter()
const route = useRoute()
const ability = useAbility()
const { brand } = useBranding()

loadBranding()

const form = reactive({ username: '', password: '' })
const showPassword = ref(false)
const loading = ref(false)
const error = ref('')

useAutoClearAlerts(error)

function resolvePostLoginTarget(): string | { name: 'attendance-dashboard' } {
  const raw = route.query.to

  const target = typeof raw === 'string'
    ? raw.trim()
    : Array.isArray(raw)
      ? raw[0]?.trim() ?? ''
      : ''

  if (
    target.startsWith('/attendance')
    && target !== '/attendance'
    && !target.startsWith('/attendance/login')
  )
    return target

  return { name: 'attendance-dashboard' }
}

async function handleLogin() {
  loading.value = true
  error.value = ''
  try {
    await authStore.login({ username: form.username.trim(), password: form.password })

    const userAbilityRules = attendanceRoleToCaslRules(authStore.user?.role)

    ability.update(userAbilityRules)

    await router.push(resolvePostLoginTarget())
  }
  catch (e: unknown) {
    const message = formatApiError(e, 'Login failed. Check credentials.')

    if (message === 'Account disabled') {
      error.value = brand.value.key === 'cpa'
        ? 'Office login is disabled. Use Staff shift login with Employee ID and PIN.'
        : 'Office login is disabled. Use Staff shift login with staff code and PIN.'
    }
    else {
      error.value = message
    }
  }
  finally {
    loading.value = false
  }
}
</script>

<template>
  <div
    class="d-flex align-center justify-center"
    style="min-height: 100vh; background: rgb(var(--v-theme-background))"
  >
    <VCard
      class="pa-6"
      max-width="440"
      width="100%"
    >
      <img
        :src="brand.logo"
        :alt="brand.loginTitle"
        class="d-block mx-auto mb-3"
        style="height: 72px; width: auto;"
      >
      <VCardTitle class="text-h5 text-center mb-2">
        {{ brand.loginTitle }}
      </VCardTitle>
      <VCardSubtitle class="text-center mb-4">
        Office sign in with Username and Password
      </VCardSubtitle>

      <VAlert
        v-if="error"
        type="error"
        variant="tonal"
        class="mb-4"
        closable
        @click:close="error = ''"
      >
        {{ error }}
      </VAlert>

      <VForm @submit.prevent="handleLogin">
        <VTextField
          v-model="form.username"
          label="Username"
          prepend-inner-icon="ri-user-line"
          class="mb-3"
          :rules="[requiredValidator]"
        />
        <VTextField
          v-model="form.password"
          label="Password"
          :type="showPassword ? 'text' : 'password'"
          prepend-inner-icon="ri-lock-line"
          autocomplete="current-password"
          class="mb-4"
          :rules="[requiredValidator]"
        >
          <template #append-inner>
            <VIcon
              :icon="showPassword ? 'ri-eye-off-line' : 'ri-eye-line'"
              style="cursor: pointer"
              @click="showPassword = !showPassword"
            />
          </template>
        </VTextField>
        <VBtn
          type="submit"
          block
          color="primary"
          :loading="loading"
          size="large"
        >
          Sign In
        </VBtn>
      </VForm>
      <div class="d-flex align-center justify-center mt-4">
        <RouterLink
          class="text-primary"
          to="/staff/shifts"
        >
          Staff shift login
        </RouterLink>
        <HelpBubble :text="brand.key === 'cpa' ? '員工用 Employee ID 同 PIN 登入員工頁。辦公室登入關掉都用得。' : '員工用編號同 PIN 登入員工頁，自己申請更。'" />
      </div>
    </VCard>
  </div>
</template>
