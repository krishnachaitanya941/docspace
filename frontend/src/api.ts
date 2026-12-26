export type User = { id: number; name: string; email?: string }
export type Permission = 'viewer' | 'editor'
export type Role = 'owner' | Permission
export type Draft = { title: string; content: string }
export type DocumentSummary = {
  id: number; title: string; owner: User; role: Role; shared: boolean
  version: number; createdAt: string; updatedAt: string
}
export type Document = DocumentSummary & Draft
export type Share = { id: number; user: User; permission: Permission }
export type Session = { token: string; user: User }

const base = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '')
export const tokenKey = 'docspace.session'

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message)
  }
}

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers)
  const token = localStorage.getItem(tokenKey)
  if (token) headers.set('Authorization', `Bearer ${token}`)
  if (typeof options.body === 'string') headers.set('Content-Type', 'application/json')
  const response = await fetch(`${base}/api${path}`, {
    ...options, headers,
    signal: options.signal ?? AbortSignal.timeout(15_000),
  })
  if (response.status === 204) return undefined as T
  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    throw new ApiError(response.status, body.error ?? 'The request failed. Try again.')
  }
  return response.json()
}

export function write(method: string, data: unknown): RequestInit {
  return { method, body: JSON.stringify(data) }
}

export function message(error: unknown) {
  if (error instanceof ApiError) return error.message
  return 'Could not reach DocSpace. Check your connection and try again.'
}

export function formatDate(value: string) {
  return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' })
    .format(new Date(value))
}
