import { ofetch } from 'ofetch'
import { readonly, ref } from 'vue'

export interface FeatureFlags {
  inventory: boolean
  jobManagement: boolean
  officeScanBilling: boolean
}

const apiBase = String(import.meta.env.VITE_ATTENDANCE_API_URL || 'http://localhost:8000/api').replace(/\/$/, '')

const featureFlags = ref<FeatureFlags>({ inventory: false, jobManagement: false, officeScanBilling: true })

let loadPromise: Promise<void> | null = null

export function loadFeatureFlags(): Promise<void> {
  if (!loadPromise) {
    loadPromise = ofetch<{ inventory?: boolean; job_management?: boolean; office_scan_billing?: boolean }>(`${apiBase}/features`)
      .then(data => {
        featureFlags.value = {
          inventory: !!data?.inventory,
          jobManagement: !!data?.job_management,
          officeScanBilling: data?.office_scan_billing !== false,
        }
      })
      .catch(() => {
        featureFlags.value = { inventory: false, jobManagement: false, officeScanBilling: true }
        loadPromise = null
      })
  }

  return loadPromise
}

export function useFeatureFlags() {
  return {
    featureFlags: readonly(featureFlags),
    loadFeatureFlags,
  }
}
