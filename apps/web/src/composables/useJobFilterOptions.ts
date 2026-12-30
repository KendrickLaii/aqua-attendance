import { type JobListItem, listJobListItems } from '@/api/attendance/jobLists'
import { formatApiError } from '@/utils/formatApiDetail'

/** Role and Firm Grade choices for list filters. Inactive items stay so old lines can be found. */
export function useJobFilterOptions(onError: (message: string) => void) {
  const items = ref<JobListItem[]>([])

  const optionsFor = (key: JobListItem['list_key'], all: string) => computed(() => [
    { title: all, value: '' },
    ...items.value
      .filter(item => item.list_key === key)
      .sort((a, b) => Number(b.is_active) - Number(a.is_active))
      .map(item => ({ title: item.is_active ? item.label : `${item.label} (inactive)`, value: item.id })),
  ])

  async function loadFilterOptions() {
    try {
      items.value = await listJobListItems({ include_inactive: true })
    }
    catch (e) {
      onError(formatApiError(e, 'Could not load filters.'))
    }
  }

  return {
    roleOptions: optionsFor('role', 'All roles'),
    gradeOptions: optionsFor('grade', 'All grades'),
    loadFilterOptions,
  }
}
