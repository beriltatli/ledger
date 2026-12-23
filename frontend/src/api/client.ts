const TOKEN_KEY = 'ledger.token'
const BASE = '/api/v1'

export class ApiError extends Error {
  readonly status: number
  readonly code: string

  constructor(status: number, code: string, message: string) {
    super(message)
    this.status = status
    this.code = code
  }
}

let onUnauthorized = () => {}

export const session = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (token: string) => localStorage.setItem(TOKEN_KEY, token),
  clear: () => localStorage.removeItem(TOKEN_KEY),
  /** Called when the API rejects a token that we did send, i.e. it expired. */
  onExpired: (handler: () => void) => {
    onUnauthorized = handler
  },
}

export type Params = Record<string, string | number | boolean | null | undefined>

function toQuery(params: Params = {}): string {
  const query = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== '') query.set(key, String(value))
  }
  const text = query.toString()
  return text && `?${text}`
}

async function send(method: string, path: string, body?: unknown): Promise<Response> {
  const headers = new Headers()
  const token = session.get()
  if (token) headers.set('Authorization', `Bearer ${token}`)
  const isForm = body instanceof FormData || body instanceof URLSearchParams
  if (body !== undefined && !isForm) headers.set('Content-Type', 'application/json')

  let response: Response
  try {
    response = await fetch(BASE + path, {
      method,
      headers,
      body: body === undefined ? undefined : isForm ? body : JSON.stringify(body),
    })
  } catch {
    throw new ApiError(0, 'network', 'The server could not be reached. Check your connection.')
  }
  if (response.ok) return response

  if (response.status === 401 && token) onUnauthorized()
  const error = await response.json().catch(() => null)
  throw new ApiError(
    response.status,
    error?.code ?? 'unknown',
    error?.detail ?? `The server answered with an error (${response.status}).`,
  )
}

async function json<T>(method: string, path: string, body?: unknown): Promise<T> {
  const response = await send(method, path, body)
  return response.status === 204 ? (undefined as T) : response.json()
}

export const api = {
  get: <T>(path: string, params?: Params) => json<T>('GET', path + toQuery(params)),
  post: <T>(path: string, body?: unknown) => json<T>('POST', path, body),
  put: <T>(path: string, body: unknown) => json<T>('PUT', path, body),
  patch: <T>(path: string, body: unknown) => json<T>('PATCH', path, body),
  delete: (path: string) => json<void>('DELETE', path),
  /** Fetch with the token and hand the file to the browser. */
  async download(path: string, params: Params, filename: string) {
    const blob = await (await send('GET', path + toQuery(params))).blob()
    const link = document.createElement('a')
    link.href = URL.createObjectURL(blob)
    link.download = filename
    link.click()
    URL.revokeObjectURL(link.href)
  },
}
