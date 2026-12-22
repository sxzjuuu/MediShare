import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'

export type Role = 'PLATFORM_ADMIN' | 'DONOR' | 'RECIPIENT' | 'VERIFIER'
export interface User { id: number; name: string; email: string; role: Role; organization: string | null; org_id: number | null; org_status: string | null }
export interface Page<T> { items: T[]; total: number; page: number; limit: number }
export type Data = Record<string, unknown>
export const endpoint = '/api/v1'
export const label = (value: unknown) => typeof value === 'string'
  ? value.replaceAll('_', ' ').toLowerCase().replace(/(^|\s)\S/g, match => match.toUpperCase()) : String(value ?? '—')
export const dateLabel = (value: unknown) => typeof value === 'string'
  ? new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeZone: 'UTC' }).format(new Date(value)) : '—'
export const number = (value: unknown) => typeof value === 'number' ? value.toLocaleString() : '—'

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

export async function api<T>(path: string, method = 'GET', body?: unknown, signal?: AbortSignal): Promise<T> {
  const csrf = document.cookie.split('; ').find(value => value.startsWith('medishare_csrf='))?.split('=')[1]
  const headers: Record<string, string> = {}
  if (csrf && method !== 'GET') headers['X-CSRF-Token'] = decodeURIComponent(csrf)
  if (body !== undefined && !(body instanceof FormData)) headers['Content-Type'] = 'application/json'
  let response: Response
  try {
    response = await fetch(endpoint + path, { method, headers, signal, credentials: 'same-origin',
      body: body === undefined ? undefined : body instanceof FormData ? body : JSON.stringify(body) })
  } catch (error) {
    if (signal?.aborted) throw error
    throw new ApiError(0, 'MediShare is unreachable. Check that the local services are running.')
  }
  const contentType = response.headers.get('content-type') ?? ''
  const data = contentType.includes('application/json') ? await response.json() : null
  if (!response.ok) {
    const issues = Array.isArray(data?.issues) ? data.issues.map((issue: { field: string; message: string }) =>
      issue.field.split('.').slice(1).join(' ') + ' · ' + issue.message).join(' ') : ''
    throw new ApiError(response.status, issues || data?.detail || 'The server could not complete this action.')
  }
  return data as T
}

export function useData<T>(path: string, enabled = true) {
  return useQuery({queryKey: [path], queryFn: ({ signal }) => api<T>(path, 'GET', undefined, signal), enabled,
    retry: (count, error) => count < 1 && error instanceof ApiError && error.status >= 500})
}

export function useWrite<T = Data>(message?: string) {
  const client = useQueryClient()
  return useMutation({mutationFn: ({ path, body, method = 'POST' }: {path: string; body?: unknown; method?: string}) =>
    api<T>(path, method, body), onSuccess: () => {
      if (message) toast.success(message)
      void client.invalidateQueries()
    }, onError: error => toast.error(error.message)})
}
