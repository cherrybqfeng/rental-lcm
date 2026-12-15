import { describe, it, expect, beforeEach, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import Login from '../pages/Login.vue'
import ContractDetail from '../pages/ContractDetail.vue'
import DialogHost from '../components/DialogHost.vue'
import { routes } from '../router'
import { ME, mockApi } from './helpers'
import { applyMe, auth } from '../stores/auth'

beforeEach(() => {
  document.body.innerHTML = ''
  sessionStorage.clear()
  auth.user = null
  auth.perms = {}
  auth.loaded = false
  applyMe(ME())
  Object.assign(URL, { createObjectURL: vi.fn(() => 'blob:local'), revokeObjectURL: vi.fn() })
})

const loginRouter = () => {
  const r = createRouter({ history: createMemoryHistory(), routes })
  r.push('/login')
  return r.isReady().then(() => r)
}

const detailRouter = () => {
  const r = createRouter({ history: createMemoryHistory(), routes })
  r.push('/contracts/C-2026-001')
  return r.isReady().then(() => r)
}

const detailApi = {
  'GET /contracts/C-2026-001': () => ({ contract_no: 'C-2026-001', tenant: '租户A', lc: 'leasing' }),
  'GET /contracts/C-2026-001/units': () => ({ items: [] }),
  'GET /contracts/C-2026-001/payment-plan': () => ({ items: [], total: 0 }),
  'GET /contracts/C-2026-001/documents': () => ({
    items: [{ doc_id: 'D-01', name: 'lease.pdf', doc_type: '主合同', version: 1, signed_flag: false,
              size: 1024, sha256: 'a'.repeat(64), cloud_path: '', upload_at: '2026-12-13' }],
  }),
}

async function openDocsTab(w: any) {
  const tabs = w.findAll('.tabs .t')
  const docsTab = tabs.find((t: any) => t.text().includes('文档'))
  if (docsTab) await docsTab.trigger('click')
  await flushPromises()
}

describe('合同附件（本地文档库）', () => {
  it('登录页不再提供 WorkBuddy 登录入口', async () => {
    mockApi({ 'GET /auth/wecom/status': () => ({ enabled: false }) })
    const r = await loginRouter()
    const w = mount(Login, { global: { plugins: [r] }, attachTo: document.body })
    await flushPromises()
    expect(w.text()).not.toContain('WorkBuddy')
  })

  it('上传走本地 multipart，不再发送 cloud_path', async () => {
    const calls = mockApi({
      ...detailApi,
      'POST /contracts/C-2026-001/documents': () => ({ doc_id: 'D-02', sha256: 'b'.repeat(64) }),
    })
    const r = await detailRouter()
    const w = mount(ContractDetail, { global: { plugins: [r] }, props: { no: 'C-2026-001' }, attachTo: document.body })
    const host = mount(DialogHost, { attachTo: document.body })
    await flushPromises()
    await openDocsTab(w)

    const input = w.find('input[type=file]')
    expect(input.exists()).toBe(true)
    const file = new File([new Uint8Array([1, 2, 3])], 'lease.pdf', { type: 'application/pdf' })
    Object.defineProperty(input.element, 'files', { value: [file], configurable: true })
    await input.trigger('change')
    await flushPromises()
    const submit = host.find('button.btn-p')
    expect(submit.exists()).toBe(true)
    await submit.trigger('click')
    await flushPromises()

    const post = calls.find((c) => c.method === 'POST' && c.path.includes('/documents'))
    expect(post).toBeTruthy()
    expect(post!.body).toBeInstanceOf(FormData)
    expect(post!.body.get('file')).toBeTruthy()
    expect(post!.body.has('cloud_path')).toBe(false)
  })

  it('本地附件可带令牌下载', async () => {
    const calls = mockApi({
      ...detailApi,
      'GET /contracts/C-2026-001/documents/D-01/file': () => new Response(new Uint8Array([37, 80, 68, 70]), { status: 200 }),
    })
    const r = await detailRouter()
    const w = mount(ContractDetail, { global: { plugins: [r] }, props: { no: 'C-2026-001' }, attachTo: document.body })
    await flushPromises()
    await openDocsTab(w)

    const link = w.findAll('a.btn-o.btn-s').find((a) => a.text() === '下载')
    expect(link).toBeTruthy()
    await link!.trigger('click')
    await flushPromises()
    expect(calls.some((c) => c.method === 'GET' && c.path === '/contracts/C-2026-001/documents/D-01/file')).toBe(true)
  })
})


describe('合同详情 · 四级单价', () => {
  it('展示①②③④四级单价，未退租时④显示待生成', async () => {
    mockApi({
      ...detailApi,
      'GET /contracts/C-2026-001': () => ({
        contract_no: 'C-2026-001', tenant: '租户A', lc: 'leasing', area: 168,
        price_day: 2.5, ner: 2.28, unit_price_contract: 2.5, unit_price_concession: 2.28,
        unit_price_cost: 2.12, unit_price_actual: null,
      }),
    })
    const r = await detailRouter()
    const w = mount(ContractDetail, { global: { plugins: [r] }, props: { no: 'C-2026-001' }, attachTo: document.body })
    await flushPromises()
    const text = w.text()
    expect(text).toContain('① 合同单价')
    expect(text).toContain('¥2.5000 /㎡·天')
    expect(text).toContain('② 让利单价')
    expect(text).toContain('¥2.2800 /㎡·天')
    expect(text).toContain('③ 成本单价')
    expect(text).toContain('¥2.1200 /㎡·天')
    expect(text).toContain('④ 实际单价')
    expect(text).toContain('退租完结后生成')
  })
})
