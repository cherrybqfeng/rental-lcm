// 登录态：令牌存 sessionStorage（api/client），用户信息与权限在内存
import { reactive } from 'vue'
import { api, token } from '../api/client'
import type { Any } from '../lib/forms'

const RANK: Record<string, number> = { none: 0, read: 1, full: 2 }

export const auth = reactive({ user: null as Any | null, perms: {} as Record<string, string>, loaded: false })

export function applyMe(me: { user: Any; permissions?: string[] }) {
  auth.user = me.user
  const p: Record<string, string> = {}
  for (const s of me.permissions ?? []) { const [c, l] = s.split(':'); p[c] = l }
  auth.perms = p
  auth.loaded = true
}

export async function loadMe(): Promise<boolean> {
  if (!token.get()) { auth.user = null; auth.loaded = true; return false }
  try { applyMe(await api('/auth/me')); return true } catch { token.clear(); auth.user = null; auth.loaded = true; return false }
}

/** 是否具备某权限（默认只读即可）。服务端始终会再校验，这里只用于隐藏无权限的入口 */
export const can = (code: string, level: 'read' | 'full' = 'read') => (RANK[auth.perms[code] ?? 'none'] ?? 0) >= RANK[level]

export async function logout() {
  try { await api('/auth/logout', { method: 'POST' }) } catch { /* 令牌可能已失效 */ }
  token.clear()
  auth.user = null
  auth.perms = {}
}
