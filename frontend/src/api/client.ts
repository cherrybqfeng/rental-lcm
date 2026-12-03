// 轻量 API 客户端：Bearer 令牌存 sessionStorage（关闭标签即失效，不落盘）；错误统一为 ApiError。
const KEY = 'lcm.token'

export class ApiError extends Error {
  constructor(public status: number, public code: string, message: string, public details?: unknown) {
    super(message)
  }
}

function store(): Storage | null {
  try {
    return window.sessionStorage
  } catch {
    return null
  }
}

export const token = {
  get: () => store()?.getItem(KEY) ?? null,
  set: (t: string) => store()?.setItem(KEY, t),
  clear: () => store()?.removeItem(KEY),
}

export async function api<T = any>(path: string, init: { method?: string; body?: unknown; headers?: Record<string, string> } = {}): Promise<T> {
  const headers: Record<string, string> = { Accept: 'application/json' }
  const t = token.get()
  if (t) headers.Authorization = `Bearer ${t}`
  Object.assign(headers, init.headers)
  const isForm = typeof FormData !== 'undefined' && init.body instanceof FormData
  if (init.body !== undefined && !isForm) headers['Content-Type'] = 'application/json'
  const res = await fetch(`/api/v1${path}`, {
    method: init.method ?? 'GET',
    headers,
    body: init.body === undefined ? undefined : isForm ? (init.body as FormData) : JSON.stringify(init.body),
  })
  if (res.status === 204) return undefined as T
  let data: any = null
  try {
    data = await res.json()
  } catch {
    /* 非 JSON 响应 */
  }
  if (!res.ok) {
    if (res.status === 401) token.clear()
    throw new ApiError(res.status, data?.code ?? 'ERROR', data?.message ?? `请求失败（${res.status}）`, data?.details)
  }
  return data as T
}

/** 下载文件（如台账 xlsx 导出）：带令牌的 GET，返回 Blob */
export async function apiBlob(path: string): Promise<Blob> {
  const headers: Record<string, string> = {}
  const t = token.get()
  if (t) headers.Authorization = `Bearer ${t}`
  const res = await fetch(`/api/v1${path}`, { headers })
  if (!res.ok) {
    let data: any = null
    try { data = await res.json() } catch { /* 非 JSON */ }
    if (res.status === 401) token.clear()
    throw new ApiError(res.status, data?.code ?? 'ERROR', data?.message ?? `请求失败（${res.status}）`)
  }
  return res.blob()
}
