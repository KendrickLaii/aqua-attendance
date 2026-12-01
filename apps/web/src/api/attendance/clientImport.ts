import { $attendanceApi } from '@/utils/attendanceApi'

export interface ClientImportIssue {
  excel_row: number
  code: string | null
  name: string | null
  level: 'warning' | 'error'
  message: string
  will_import: boolean
}

export interface ClientImportResult {
  registered_location_id: string
  scan_location_ids: string[]
  created: number
  updated: number
  skipped: number
  warnings: number
  errors: number
  issues: ClientImportIssue[]
  committed: boolean
}

function clientImportBody(file: File): FormData {
  const body = new FormData()

  body.append('file', file)

  return body
}

export async function previewClientImport(file: File): Promise<ClientImportResult> {
  return await $attendanceApi<ClientImportResult>('/units/client-import/preview', {
    method: 'POST',
    body: clientImportBody(file),
  })
}

export async function commitClientImport(file: File): Promise<ClientImportResult> {
  return await $attendanceApi<ClientImportResult>('/units/client-import', {
    method: 'POST',
    body: clientImportBody(file),
  })
}
