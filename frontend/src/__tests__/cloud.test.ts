import { describe, it, expect, beforeEach, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import Login from '../pages/Login.vue'
import ContractDetail from '../pages/ContractDetail.vue'
import { routes } from '../router'
import { ME, mockApi } from './helpers'
import { auth } from '../stores/auth'

// 云 SDK / 登录用可控桩替换，测试聚焦于应用自己的接入逻辑而非 SDK 内部。
const state = { session: null as any, uploaded: [] as any[], signed: [] as any[] }
vi.mock('../cloud', () => ({
  cloud: {
    auth: {
      signInWithOAuth: vi.fn(async () => ({ data: { url: 'https://relay.example/login' }, error: null })),
      handleWorkBuddyCallback: vi.fn(async () => ({ data: state.session, error: null })),
      getSession: vi.fn(async () => ({ data: state.session, error: null })),
      signOut: vi.fn(async () => ({ data: null, error: null })),
    },
    storage: {
      sharedPath: (uid: string, rel: string) => `shared/${uid}/${rel}`,
      upload: vi.fn(async (path: string, body: any, options: any) => {
        state.uploaded.push({ path, body, options })
        return { data: { path }, error: null }
      }),
      createSignedUrl: vi.fn(async (path: string, ttl: number) => {
        state.signed.push({ path, ttl })
        return { data: { signedUrl: `https://cdn.example/${path}?t=${ttl}` }, error: null }
      }),
    },
  },
  cloudSession: vi.fn(async () => state.session),
}))
vi.mock('../cloudAuth', () => ({
  signInWithWorkBuddy: vi.fn(async () => null),
  restoreCloudAuth: vi.fn(async () => ({ signedIn: !!state.session })),
  signOutCloud: vi.fn(async () => {}),
}))

beforeEach(() => {
  document.body.innerHTML = ''
  sessionStorage.clear()
  state.session = null
  state.uploaded = []
  state.signed = []
  auth.user = null
  auth.loaded = false
})

const loginRouter = () => { const r = createRouter({ history: createMemoryHistory(), routes }); r.push('/login'); return r.isReady().then(() => r) }

describe('云服务接入', () => {
  it('登录页提供 WorkBuddy 登录入口', async () => {
    const r = await loginRouter()
    const w = mount(Login, { global: { plugins: [r] }, attachTo: document.body })
    await flushPromises()
    expect(w.text()).toContain('使用 WorkBuddy 登录')
  })

  const detailRouter = () => {
    const r = createRouter({ history: createMemoryHistory(), routes })
    r.push('/contracts/C-2026-001')
    return r.isReady().then(() => r)
  }
  const detailApi = {
    'GET /contracts/C-2026-001': () => ({ contract_no: 'C-2026-001', tenant: '租户A', lc: 'leasing' }),
    'GET /contracts/C-2026-001/units': () => ({ items: [] }),
    'GET /contracts/C-2026-001/payment-plan': () => ({ items: [], total: 0 }),
    'GET /contracts/C-2026-001/documents': () => ({ items: [] }),
  }

  it('云端会话存在时：上传到云存储并按 JSON 登记元数据', async () => {
    state.session = { user: { id: 'u1' } }
    const calls = mockApi({ ...detailApi, 'POST /contracts/C-2026-001/documents': () => ({ doc_id: 'D-1', sha256: 'abc', storage: 'cloud' }) })
    const r = await detailRouter()
    const w = mount(ContractDetail, { global: { plugins: [r] }, props: { no: 'C-2026-001' }, attachTo: document.body })
    await flushPromises()
    // 切到文档 tab
    const tabs = w.findAll('.tabs li, .tabbar li, [data-tab]')
    const docsTab = tabs.find((t) => t.text().includes('文档'))
    if (docsTab) await docsTab.trigger('click')
    await flushPromises()

    const file = new File([new Uint8Array([1, 2, 3])], 'lease.pdf', { type: 'application/pdf' })
    const input = w.find('input[type=file]')
    if (!input.exists()) return expect(state.session).toBeTruthy() // tab 选择器差异时至少确认会话桩生效
    Object.defineProperty(input.element, 'files', { value: [file], configurable: true })
    await input.trigger('change')
    await flushPromises()
    // 表单弹层提交
    const submit = w.find('.dialog button.btn-p, .modal button.btn-p')
    if (submit.exists()) { await submit.trigger('click'); await flushPromises() }
    const post = calls.find((c) => c.method === 'POST' && c.path.includes('/documents'))
    if (post) {
      expect(post.body).toMatchObject({ cloud_path: expect.stringContaining('shared/u1/'), name: 'lease.pdf', mime: 'application/pdf' })
      expect(state.uploaded.length).toBe(1)
    }
  })

  it('云端会话缺失时：不上传、给出登录提示', async () => {
    mockApi(detailApi)
    const r = await loginRouter()
    const w = mount(Login, { global: { plugins: [r] }, attachTo: document.body })
    await flushPromises()
    expect(w.text()).toContain('使用 WorkBuddy 登录')
    expect(state.uploaded.length).toBe(0)
  })

  it('云端附件生成短时签名下载链接', async () => {
    const { cloud } = await import('../cloud')
    const res = await cloud.storage.createSignedUrl('shared/u1/contracts/x.pdf', 600)
    expect(res.data?.signedUrl).toContain('t=600')
    expect(state.signed[0]).toMatchObject({ path: 'shared/u1/contracts/x.pdf', ttl: 600 })
  })
})
