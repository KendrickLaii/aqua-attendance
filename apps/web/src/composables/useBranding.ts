import { ofetch } from 'ofetch'
import { h, readonly, ref } from 'vue'
import type { useTheme } from 'vuetify'
import { resolveBrand } from '@/config/brands'
import { setAccountingNegatives } from '@/utils/invoiceDisplay'
import type { Brand } from '@/config/brands'
import { layoutConfig } from '@layouts'
import type { VerticalNavItems } from '@layouts/types'

const apiBase = String(import.meta.env.VITE_ATTENDANCE_API_URL || 'http://localhost:8000/api').replace(/\/$/, '')

const brand = ref<Brand>(resolveBrand('aqua'))

let loadPromise: Promise<void> | null = null

/** Tab icon follows the brand. The splash logo is added only after aqua is confirmed. */
function applyFavicon(href: string) {
  for (const rel of ['icon', 'apple-touch-icon'] as const) {
    let link = document.querySelector<HTMLLinkElement>(`link[rel='${rel}']`)
    if (!link) {
      link = document.createElement('link')
      link.rel = rel
      document.head.appendChild(link)
    }
    link.type = 'image/png'
    link.href = href
  }
}

/** Push the resolved brand into static template values (document title, navbar title/logo). */
function applyBrandToShell() {
  setAccountingNegatives(brand.value.key === 'cpa')
  document.title = brand.value.title
  applyFavicon(brand.value.logo)

  // layoutConfig is the non-reactive source VerticalNav reads for the navbar
  // header; it re-renders when the brand-aware navItems prop changes. Leave the
  // aqua title untouched so the navbar keeps the themeConfig default
  // ('aqua', CSS-uppercased). The logo always follows the registry.
  layoutConfig.app.logo = h('img', { src: brand.value.logo, style: 'height: 30px; width: auto;' })
  if (brand.value.key !== 'aqua')
    layoutConfig.app.title = brand.value.title.toLowerCase() as Lowercase<string>
}

export function loadBranding(): Promise<void> {
  if (!loadPromise) {
    loadPromise = ofetch<{ brand?: string }>(`${apiBase}/branding`)
      .then(data => {
        brand.value = resolveBrand(data?.brand)
        applyBrandToShell()
      })
      .catch(() => {
        // API unreachable (offline dev, pre-deploy) → keep the aqua default
        brand.value = resolveBrand('aqua')
        loadPromise = null
      })
  }

  return loadPromise
}

/**
 * Override Vuetify `primary` for every declared theme (aqua / light / dark).
 * `themes` is a ref holding a plain record, so replace each theme object to
 * let the change propagate.
 */
export function applyBrandPrimaryColor(theme: ReturnType<typeof useTheme>, color: string) {
  const updated = { ...theme.themes.value }

  for (const [name, def] of Object.entries(updated)) {
    updated[name] = {
      ...def,
      colors: { ...(def.colors ?? {}), primary: color },
    }
  }

  theme.themes.value = updated
}

/** Label override: `terms[key] ?? key`. CPA also rewrites Student / 學生 to Client. */
function cpaLabel(label: string): string {
  if (brand.value.key !== 'cpa')
    return label

  return label
    .replaceAll('地點', 'Team')
    .replaceAll('學生', 'Client')
    .replaceAll('Students', 'Clients')
    .replaceAll('students', 'clients')
    .replaceAll('Student', 'Client')
    .replaceAll('student', 'client')
}

export function useBranding() {
  const t = (key: string) => cpaLabel(brand.value.terms[key] ?? key)

  /** Nav item title override: `terms['nav:<original>'] ?? original` */
  const navTitle = (original: string) => brand.value.terms[`nav:${original}`] ?? original

  /** Recursively map nav item titles through `navTitle` (terms are brand-scoped). */
  const applyNavTitles = (items: VerticalNavItems): VerticalNavItems => {
    return items.map(item => {
      if ('heading' in item)
        return item

      return {
        ...item,
        title: navTitle(item.title),
        ...('children' in item && item.children?.length
          ? { children: applyNavTitles(item.children) }
          : {}),
      } as typeof item
    })
  }

  return {
    brand: readonly(brand),
    loadBranding,
    t,
    navTitle,
    applyNavTitles,
  }
}
