// 测试辅助：按「方法 路径」模拟接口，记录调用；挂载带路由的应用
import { vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory } from 'vue-router'
import { createAppRouter } from '../router'
import App from '../App.vue'
import { auth } from '../stores/auth'
import { dialog } from '../stores/dialog'

export interface Call { method: string; path: string; body: any; headers: Record<string, string> }
type Handler = (c: Call) => unknown | Response

export function mockApi(handlers: Record<string, Handler>) {
  const calls: Call[] = []
  vi.stubGlobal('fetch', vi.fn(async (url: string, init: any = {}) => {
    const path = String(url).replace('/api/v1', '')
    const method = init.method ?? 'GET'
    let body: any = init.body
    if (typeof body === 'string') { try { body = JSON.parse(body) } catch { /* 非 JSON */ } }
    const call: Call = { method, path, body, headers: init.headers ?? {} }
    calls.push(call)
    const key = Object.keys(handlers).find((k) => {
      const [m, p] = k.split(' ')
      return m === method && (p.endsWith('*') ? path.startsWith(p.slice(0, -1)) : path === p || path.split('?')[0] === p)
    })
    if (!key) return new Response(JSON.stringify({ code: 'NOT_FOUND', message: `未模拟：${method} ${path}` }), { status: 404 })
    const r = handlers[key](call)
    if (r instanceof Response) return r
    return r === undefined ? new Response(null, { status: 204 }) : new Response(JSON.stringify(r), { status: 200 })
  }))
  return calls
}

export const ME = (perms: string[] = ['contract.view:full', 'contract.create:full', 'receivable.manage:full', 'unit.view:full', 'unit.status_change:full', 'unit.split:full', 'exit.manage:full', 'user.view:full', 'plan.edit_unreconciled:full', 'master.manage:read'], user: Record<string, any> = {}) => ({
  user: { user_id: 1, name: '张财务', role: '财务', must_change_password: false, ...user }, permissions: perms,
})

export async function mountApp(path = '/') {
  sessionStorage.setItem('lcm.token', 't')
  auth.user = null
  auth.perms = {}
  auth.loaded = false
  dialog.form = null
  dialog.confirm = null
  dialog.toast = ''
  const router = createAppRouter(createMemoryHistory())
  router.push(path)
  await router.isReady()
  const w = mount(App, { global: { plugins: [router] }, attachTo: document.body })
  await flushPromises()
  await new Promise((r) => setTimeout(r, 0))
  await flushPromises()
  return { w, router }
}

export const settle = async () => { await flushPromises(); await new Promise((r) => setTimeout(r, 0)); await flushPromises() }
