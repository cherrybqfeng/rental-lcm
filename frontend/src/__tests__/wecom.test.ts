import { describe, it, expect, beforeEach, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { createMemoryHistory } from 'vue-router'
import { createAppRouter } from '../router'
import App from '../App.vue'
import { ME, mockApi, settle } from './helpers'
import { token } from '../api/client'
import { auth } from '../stores/auth'

beforeEach(() => { document.body.innerHTML = ''; sessionStorage.clear(); auth.user = null; auth.loaded = false })

const common = {
  'GET /auth/me': () => ME(['contract.view:full']),
  'GET /contracts': () => ({ items: [], total: 0 }),
  'GET /reminders': () => ({ items: [], unread: 0, total: 0 }),
  'GET /units': () => [],
}

describe('企业微信单点登录', () => {
  it('回调页用一次性 Cookie 换令牌，写入会话并进入概览', async () => {
    mockApi({ ...common, 'POST /auth/wecom/session': () => ({ token: 'wecom-token' }) })
    const router = createAppRouter(createMemoryHistory())
    router.push('/wecom/callback')
    await router.isReady()
    const w = mount(App, { global: { plugins: [router] }, attachTo: document.body })
    await settle()
    expect(token.get()).toBe('wecom-token')
    await vi.waitFor(() => expect(router.currentRoute.value.name).toBe('overview'), { timeout: 2000 })
    expect(w.find('.login-card').exists()).toBe(false)
  })

  it('回调页按签名 next 直达提醒页', async () => {
    mockApi({ ...common, 'POST /auth/wecom/session': () => ({ token: 'wecom-token' }) })
    const router = createAppRouter(createMemoryHistory())
    router.push('/wecom/callback?next=%2Freminders')
    await router.isReady()
    const w = mount(App, { global: { plugins: [router] }, attachTo: document.body })
    await settle()
    await vi.waitFor(() => expect(router.currentRoute.value.name).toBe('reminders'), { timeout: 2000 })
    expect(w.find('.login-card').exists()).toBe(false)
  })

  it('回调页忽略非法的外部跳转目标', async () => {
    mockApi({ ...common, 'POST /auth/wecom/session': () => ({ token: 'wecom-token' }) })
    const router = createAppRouter(createMemoryHistory())
    router.push('/wecom/callback?next=https%3A%2F%2Fevil.com')
    await router.isReady()
    mount(App, { global: { plugins: [router] }, attachTo: document.body })
    await settle()
    await vi.waitFor(() => expect(router.currentRoute.value.path).toBe('/'), { timeout: 2000 })
  })

  it('授权失效时停留在回调页并展示原因', async () => {
    mockApi({ ...common,
      'POST /auth/wecom/session': () => new Response(JSON.stringify({ code: 'WECOM_BRIDGE_INVALID', message: '授权已失效' }), { status: 401 }) })
    const router = createAppRouter(createMemoryHistory())
    router.push('/wecom/callback')
    await router.isReady()
    const w = mount(App, { global: { plugins: [router] }, attachTo: document.body })
    await settle()
    expect(router.currentRoute.value.name).toBe('wecom-callback')
    expect(w.text()).toContain('授权已失效')
    expect(token.get()).toBeNull()
  })
})
