// 出租矩阵 / 系统管理 / 小程序 绑定。
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'
import App from '../App.vue'
import { colKey, floorLabel, cellClass, blockGrid, renderMatrix, renderUnitModal } from '../bind/matrix'
import {
  accountRow, renderAccounts, renderAccountPanel, renderRoles, collectPermChanges, bindPermSave, bindAccountActions, renderAudit, renderPolicy, type AdminDeps,
} from '../bind/admin'
import { renderMpHome, renderMpContract } from '../bind/mp'

const unit = (o: any = {}) => ({ unit_id: '3|A|1203', block: 'A', room: '1203', floor_num: 12, rent_area: 168, unit_status: '空置', split_of: '', tenant: null, contract_no: null, contract_lc: null, ...o })
const leased = (o: any = {}) => unit({ unit_status: '在租', tenant: '客户公司214科技', contract_no: 'C-1', contract_lc: 'leasing', monthly_rent: 12775, rent_start: '2026-05-01', end_date: '2029-04-30', ...o })
const user = (o: any = {}) => ({ user_id: 1, emp_no: 'E-001', username: 'admin', name: '王 IT', dept: '信息部', post: 'IT 负责人', role: '系统管理员', role_ids: [5], data_scope: '全部',
  mfa_type: 'none', status: '启用', failed_count: 0, last_login_at: '2026-12-04 09:12', locked_until: null, must_change_password: false, phone: '138****0001', email: 'w***', ...o })

beforeEach(() => { document.body.innerHTML = ''; sessionStorage.clear() })

describe('出租矩阵', () => {
  it('列键 / 楼层名 / 状态类', () => {
    expect(colKey(unit())).toBe('03')
    expect(colKey(unit({ room: '0910', floor_num: 9 }))).toBe('10')
    expect(colKey(unit({ room: '2091', floor_num: 2 }))).toBe('091')
    expect([floorLabel(1), floorLabel(10), floorLabel(12), floorLabel(21)]).toEqual(['一层', '十层', '十二层', '二十一层'])
    expect(cellClass(leased())).toBe('st-lea')
    expect(cellClass(leased({ contract_lc: 'expired' }))).toBe('st-exp')
    expect([cellClass(unit()), cellClass(unit({ unit_status: '锁定' })), cellClass(unit({ unit_status: '退租中' })), cellClass(unit({ unit_status: '整备中' }))]).toEqual(['st-vac', 'st-loc', 'st-exi', 'st-pre'])
  })
  it('矩阵：表头列 / 楼层行 / 单元格文字（承租人 ≤6 字）/ 点击回调', () => {
    const open = vi.fn()
    const { grid, rented, vacant } = blockGrid([leased(), unit({ unit_id: '3|A|1204', room: '1204' }), unit({ unit_id: '3|A|0910', room: '0910', floor_num: 9 })], open)
    expect(Array.from(grid.querySelectorAll('.mxh .hd')).map((e) => e.textContent)).toEqual(['楼层＼房号', '03', '04', '10'])
    const rows = grid.querySelectorAll('.mxr')
    expect(rows.length).toBe(2)
    expect(rows[0].querySelector('.fl')!.textContent).toBe('九层')
    const c = grid.querySelector('.cell.st-lea') as HTMLElement
    expect(c.querySelector('.t')!.textContent).toBe('客户公司21') // 截 6 字
    c.click()
    expect(open).toHaveBeenCalledWith(expect.objectContaining({ unit_id: '3|A|1203' }))
    expect([rented, vacant]).toEqual([1, 2])
  })
  it('renderMatrix：标题 / chips / 合计 / 出租率；无 A、B 之外的数据也不报错', () => {
    mount(App, { attachTo: document.body })
    renderMatrix(document, [leased(), unit({ unit_id: '3|A|1204', room: '1204' }), unit({ unit_id: '3|B|0801', block: 'B', room: '0801', floor_num: 8, unit_status: '退租中', tenant: 'X' })], () => {})
    expect(document.querySelector('#sc-matrix .pagehead h1')!.textContent).toBe('出租矩阵 · 3 号楼（A 幢 2 间 / B 幢 1 间）')
    expect(document.getElementById('mxChipA')!.textContent).toBe('A 幢 · 2 间')
    const sum = document.querySelector('#sc-matrix .filters')!.lastElementChild!.textContent!
    expect(sum).toContain('已租 2 / 3 间')
    expect(sum).toContain('66.7%')
    expect(document.body.textContent).not.toContain('145 / 194')
    expect(document.querySelectorAll('#mx-a .cell').length).toBe(2)
  })
  it('房源弹层：基本信息 + 当前合同；空置显示「当前无合同」；文本不解析 HTML', () => {
    mount(App, { attachTo: document.body })
    renderUnitModal(document, leased({ tenant: '<img src=x>' }))
    expect(document.getElementById('unitModal')!.classList.contains('on')).toBe(true)
    expect(document.getElementById('unitTitle')!.textContent).toBe('房源详情 · 3|A|1203')
    expect(document.getElementById('unitBody')!.textContent).toContain('¥12,775.00')
    expect(document.querySelector('#unitBody img')).toBeNull()
    renderUnitModal(document, unit())
    expect(document.getElementById('unitBody')!.textContent).toContain('当前无合同')
  })
})

describe('系统管理 · 账号', () => {
  const deps = (over: Partial<AdminDeps> = {}): AdminDeps & { forms: any[] } => {
    const forms: any[] = []
    return { form: vi.fn(async (s) => { forms.push(s); return null }), confirm: () => true, notify: vi.fn(), reload: vi.fn(async () => {}), showSecret: vi.fn(), forms, ...over } as any
  }
  it('行：10 列；MFA none 显示未开启', () => {
    const tr = accountRow(user(), true)
    expect(tr.children.length).toBe(10)
    expect(tr.className).toBe('acct-row on')
    expect(tr.children[6].textContent).toBe('未开启')
    expect(tr.children[7].textContent).toBe('启用')
  })
  it('统计 / 筛选 / 选择', () => {
    mount(App, { attachTo: document.body })
    const users = [user(), user({ user_id: 2, name: '周招商', username: 'zs.zhou', status: '锁定', mfa_type: 'TOTP', last_login_at: null })]
    const sel = vi.fn()
    renderAccounts(document, users, 1, sel)
    const kpi = Array.from(document.querySelectorAll('#sys-acct .kpis .kpi .v')).map((e) => e.textContent)
    expect(kpi).toEqual(['2', '1 / 0', '1 / 2', '1'])
    expect(document.querySelectorAll('#sys-acct tr.acct-row').length).toBe(2)
    expect(Array.from(document.querySelectorAll('#sys-acct .chiprow .chip')).map((c) => c.textContent).slice(0, 5)).toEqual(['全部 2', '启用 1', '待激活 0', '锁定 1', '停用 0'])
    renderAccounts(document, users, 1, sel, { q: '', status: '锁定' })
    expect(document.querySelectorAll('#sys-acct tr.acct-row').length).toBe(1)
    renderAccounts(document, users, 1, sel, { q: 'zhou', status: '' })
    expect(document.querySelectorAll('#sys-acct tr.acct-row').length).toBe(1)
    ;(document.querySelector('#sys-acct tr.acct-row') as HTMLElement).click()
    expect(sel).toHaveBeenCalledWith(expect.objectContaining({ user_id: 2 }))
  })
  it('详情面板：只留选中账号；锁定账号有「解锁」；停用走表单（原因必填）并调接口', async () => {
    mount(App, { attachTo: document.body })
    sessionStorage.setItem('lcm.token', 't')
    const d = deps()
    d.form = vi.fn(async (s: any) => { d.forms.push(s); return { reason: '离职' } }) as any
    const calls: any[] = []
    vi.stubGlobal('fetch', vi.fn(async (u: string, init: any) => { calls.push({ u, b: JSON.parse(init.body) }); return new Response('{}') }))
    renderAccountPanel(document, user({ status: '锁定', user_id: 7 }), d)
    expect(document.querySelectorAll('#acctPanels .acct-detail').length).toBe(1)
    const btns = Array.from(document.querySelectorAll<HTMLButtonElement>('#acctPanels button'))
    expect(btns.map((b) => b.textContent)).toEqual(['解锁', '停用账号'])
    btns[1].click()
    await vi.waitFor(() => expect(d.reload).toHaveBeenCalled())
    expect(d.forms[0].fields[0]).toMatchObject({ key: 'reason', required: true })
    expect(calls[0]).toEqual({ u: '/api/v1/admin/users/7/status', b: { action: 'disable', reason: '离职' } })
  })
  it('新增账号：表单 → 创建 → 展示一次性口令', async () => {
    mount(App, { attachTo: document.body })
    sessionStorage.setItem('lcm.token', 't')
    const d = deps()
    d.form = vi.fn(async (s: any) => { d.forms.push(s); return { username: 'zs.new', name: '新人', role: '招商', data_scope: '本部门' } }) as any
    vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({ username: 'zs.new', temp_password: 'Tmp-1234' }), { status: 201 })))
    bindAccountActions(document, d, () => [{ name: '招商' }, { name: '财务' }])
    ;(document.querySelector('#sc-roles .pagehead .acts .btn-p') as HTMLElement).click()
    await vi.waitFor(() => expect(d.showSecret).toHaveBeenCalled())
    expect(d.forms[0].fields.find((f: any) => f.key === 'role').options.map((o: any) => o.value)).toEqual(['招商', '财务'])
    expect((d.showSecret as any).mock.calls[0][1][0]).toContain('Tmp-1234')
  })
})

describe('系统管理 · 角色权限 / 留痕 / 策略', () => {
  const roles = [{ role_id: 1, name: '决策人', is_system: false, description: '查看全局', member_count: 2 }, { role_id: 5, name: '系统管理员', is_system: true, description: '全部', member_count: 1 }]
  const perms = { 决策人: [{ code: 'contract.view', level: 'full' }, { code: 'contract.create', level: 'read' }], 系统管理员: [{ code: 'contract.view', level: 'full' }] }
  it('矩阵单元格按服务端权限渲染并记录原值；角色卡带成员数', () => {
    mount(App, { attachTo: document.body })
    renderRoles(document, roles as any, perms as any)
    const cell = (k: string) => document.querySelector<HTMLElement>(`#sys-role .perm-cell[data-perm="${k}"]`)!
    expect(cell('contract.view|决策人').textContent).toBe('●')
    expect(cell('contract.create|决策人').textContent).toBe('○')
    expect(cell('contract.create|系统管理员').textContent).toBe('—') // 服务端无记录 → 无权限
    expect(cell('contract.create|决策人').dataset.orig).toBe('○')
    expect(Array.from(document.querySelectorAll('#roleCards .rc')).map((c) => c.textContent)).toEqual(['决策人查看全局成员 2 人', '系统管理员系统内置 · 不可删除全部成员 1 人'])
  })
  it('收集变更 → 表单要原因 → 按角色 PUT；放弃修改会重载', async () => {
    mount(App, { attachTo: document.body })
    sessionStorage.setItem('lcm.token', 't')
    renderRoles(document, roles as any, perms as any)
    const c = document.querySelector<HTMLElement>('#sys-role .perm-cell[data-perm="contract.create|决策人"]')!
    c.textContent = '●'; c.setAttribute('data-changed', '1')
    expect(collectPermChanges(document)).toEqual({ 决策人: [{ code: 'contract.create', level: 'full' }] })
    const calls: any[] = []
    vi.stubGlobal('fetch', vi.fn(async (u: string, init: any) => { calls.push({ u, m: init.method, b: JSON.parse(init.body) }); return new Response('{}') }))
    const d: any = { form: vi.fn(async () => ({ reason: '需新建合同' })), notify: vi.fn(), reload: vi.fn(async () => {}), confirm: () => true, showSecret: vi.fn() }
    bindPermSave(document, d, () => roles)
    const [save, discard] = Array.from(document.querySelectorAll<HTMLElement>('#sys-role .card.t button'))
    save.click()
    await vi.waitFor(() => expect(d.reload).toHaveBeenCalled())
    expect(calls[0]).toEqual({ u: '/api/v1/admin/roles/1/permissions', m: 'PUT', b: { items: [{ code: 'contract.create', level: 'full' }], reason: '需新建合同' } })
    discard.click()
    await vi.waitFor(() => expect(d.reload).toHaveBeenCalledTimes(2))
  })
  it('无变更时不发请求', async () => {
    mount(App, { attachTo: document.body })
    const f = vi.fn()
    vi.stubGlobal('fetch', f)
    const d: any = { form: vi.fn(), notify: vi.fn(), reload: vi.fn(), confirm: () => true, showSecret: vi.fn() }
    renderRoles(document, roles as any, perms as any)
    bindPermSave(document, d, () => roles)
    ;(document.querySelector('#sys-role .card.t button') as HTMLElement).click()
    expect(d.notify).toHaveBeenCalledWith('没有未保存的权限变更')
    expect(f).not.toHaveBeenCalled()
  })
  it('留痕表与策略页', () => {
    mount(App, { attachTo: document.body })
    renderAudit(document, [{ acted_at: '2026-12-04 09:00:00', actor: '系统管理员', action: '授权', ref_type: 'role', ref_id: '1', note: '原因', before_after: { x: 1 }, source_ip: '127.0.0.1', result: '成功' },
      { acted_at: '2026-12-04 09:01:00', actor: 'u', action: '越权拒绝', ref_type: 'api', ref_id: '/x', note: '', before_after: {}, source_ip: '', result: '被拒' }], 2)
    const rows = document.querySelectorAll('#sys-audit tbody tr')
    expect(rows.length).toBe(2)
    expect(rows[1].textContent).toContain('被拒')
    expect(rows[0].textContent).toContain('{"x":1}')
    renderPolicy(document)
    expect(document.getElementById('sys-policy')!.textContent).toContain('至少 8 位')
    expect(document.getElementById('sys-policy')!.textContent).not.toContain('12 位')
  })
})

describe('小程序', () => {
  it('首页：问候、本月应收、待办卡、经营摘要', () => {
    mount(App, { attachTo: document.body })
    renderMpHome(document, { todos: [{ id: 1, category: '逾期', title: '客户A 逾期 29 日' }, { id: 2, category: '到期', title: 'T−90' }],
      summary: { active_contracts: 3, leased_area: 1234.4, month_amount: 100000, month_outstanding: 25000 } }, { name: '王财务' })
    const body = document.querySelector('#sc-mp-home .phone .body')!
    expect(body.textContent).toContain('你好，王财务')
    expect(body.textContent).toContain('本月应收 ¥100,000 · 未收 ¥25,000')
    expect(body.textContent).toContain('待办提醒（2）')
    expect(body.querySelectorAll('.mp-card').length).toBe(3) // 2 待办 + 摘要
    expect(body.textContent).toContain('在租合同 3 ｜ 在租面积 1,234 ㎡')
    expect(body.textContent).not.toContain('出租率 68.4%')
  })
  it('首页：无待办显示占位', () => {
    mount(App, { attachTo: document.body })
    renderMpHome(document, { todos: [], summary: {} }, { name: 'x' })
    expect(document.querySelector('#sc-mp-home .phone .body')!.textContent).toContain('暂无待办')
  })
  it('合同：三口径与逐期记录（已收 / 待付配色），无 NER', () => {
    mount(App, { attachTo: document.body })
    renderMpContract(document, { contract: { contract_no: 'C-1', tenant: '客户A', unit_summary: '3|A|1203', lc: 'leasing' },
      records: [{ due_date: '2026-05-05', amount: 100, received: 100, outstanding: 0, bill_status: 'paid', overdue_days: 0 },
        { due_date: '2026-08-05', amount: 100, received: 0, outstanding: 100, bill_status: 'overdue', overdue_days: 9 }] })
    const body = document.querySelector('#sc-mp-contract .phone .body')!
    expect(body.textContent).toContain('合同 C-1')
    expect(body.textContent).toContain('客户A · 3|A|1203')
    expect(body.textContent).toContain('应收¥200')
    expect(body.textContent).toContain('未收¥100')
    const cards = body.querySelectorAll('.mp-card')
    expect(cards.length).toBe(2)
    expect(cards[0].textContent).toContain('已收 ¥100.00')
    expect(cards[1].textContent).toContain('待付 ¥100.00')
    expect(cards[1].textContent).toContain('逾期 9 天')
    expect(body.textContent).not.toContain('202X-041')
  })
})
