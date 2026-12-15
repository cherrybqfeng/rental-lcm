// 应用外壳、登录、弹层、各页面的关键交互（接口用 mock，路由用内存历史）
import { describe, it, expect, beforeEach, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory } from 'vue-router'
import { createAppRouter } from '../router'
import App from '../App.vue'
import DialogHost from '../components/DialogHost.vue'
import { dialog, formAction, openForm, confirmBox } from '../stores/dialog'
import { validateValues } from '../lib/forms'
import { ME, mockApi, mountApp, settle } from './helpers'
import { token } from '../api/client'

beforeEach(() => { document.body.innerHTML = ''; sessionStorage.clear() })

const listOk = { items: [], total: 0, unread: 0, summary: { area: 0, by_lc: {} } }
const common = {
  'GET /auth/me': () => ME(),
  'GET /reminders': () => ({ items: [], unread: 3, total: 0 }),
  'GET /contracts': () => ({ items: [], total: 0, summary: { area: 0, by_lc: {} } }),
  'GET /receivables': () => ({ items: [], total: 0, totals: {} }),
  'GET /units': () => [],
}

describe('登录守卫与外壳', () => {
  it('无令牌访问任何页面 → 登录页（不显示侧栏）', async () => {
    mockApi(common)
    const router = createAppRouter(createMemoryHistory())
    router.push('/contracts')
    await router.isReady()
    const w = mount(App, { global: { plugins: [router] }, attachTo: document.body })
    await settle()
    expect(router.currentRoute.value.name).toBe('login')
    expect(w.find('#shell').exists()).toBe(false)
    expect(w.find('.login-card').exists()).toBe(true)
  })

  it('已登录：侧栏按权限显示入口；未读提醒角标', async () => {
    mockApi({ ...common, 'GET /auth/me': () => ME(['contract.view:full', 'unit.view:read', 'master.manage:read']) })
    const { w } = await mountApp('/')
    const labels = w.findAll('#mainNav a.nav').map((a) => a.text().replace(/\d+$/, ''))
    expect(labels).toEqual(['概览', '租赁合同', '房源', '客户', '收支台账', '发票管理', '报销审批', '对账', '期末转结', '供应商合同', '三水一电', '停车系统', '会议室预订', '报修管理', '库存管理', '提醒中心', '基础数据'])
    expect(w.find('#mainNav .bdg').text()).toBe('3')
    expect(w.find('.me .who').text()).toContain('张财务')
  })

  it('不存在 / 无页面权限也不白屏：各页自行处理 403', async () => {
    mockApi({ ...common, 'GET /auth/me': () => ME(['contract.view:read']), 'GET /receivables': () => new Response(JSON.stringify({ code: 'FORBIDDEN', message: '缺少权限' }), { status: 403 }) })
    const { w } = await mountApp('/ledger')
    expect(w.find('.denied').text()).toContain('无权查看应收台账')
  })

  it('退出登录：确认后调接口、清令牌、回登录页', async () => {
    const calls = mockApi({ ...common, 'POST /auth/logout': () => undefined })
    const { w, router } = await mountApp('/')
    await w.find('.me').trigger('click')
    await settle()
    expect(dialog.confirm).not.toBeNull()
    dialog.confirm!.resolve(true)
    await settle()
    expect(calls.some((c) => c.method === 'POST' && c.path === '/auth/logout')).toBe(true)
    expect(token.get()).toBeNull()
    expect(router.currentRoute.value.name).toBe('login')
  })
})

describe('登录页', () => {
  const setup = async () => {
    const router = createAppRouter(createMemoryHistory())
    router.push('/login')
    await router.isReady()
    const w = mount(App, { global: { plugins: [router] }, attachTo: document.body })
    await settle()
    return { w, router }
  }
  it('登录成功 → 保存令牌并进入概览；失败显示服务端原因', async () => {
    let ok = false
    mockApi({ ...common,
      'POST /auth/login': (c) => (c.body.password === 'good' ? { token: 'tok', user: ME().user } : new Response(JSON.stringify({ code: 'UNAUTHORIZED', message: '账号或口令错误' }), { status: 401 })) })
    const { w, router } = await setup()
    const [u, p] = w.findAll('.login-card input')
    await u.setValue('admin'); await p.setValue('bad')
    await w.find('form').trigger('submit')
    await settle()
    expect(dialog.toast).toBe('账号或口令错误')
    expect(token.get()).toBeNull()
    await p.setValue('good')
    await w.find('form').trigger('submit')
    await settle()
    ok = token.get() === 'tok'
    expect(ok).toBe(true)
    expect(router.currentRoute.value.name).toBe('overview')
  })
  it('首次登录须改密：同页切换为改密表单；两次不一致被拦；成功后清令牌回登录', async () => {
    const calls = mockApi({ ...common,
      'POST /auth/login': () => ({ token: 'tok', user: ME([], { must_change_password: true }).user }),
      'POST /auth/password': () => undefined })
    const { w } = await setup()
    const [u, p] = w.findAll('.login-card input')
    await u.setValue('admin'); await p.setValue('Init1234')
    await w.find('form').trigger('submit'); await settle()
    expect(w.text()).toContain('首次登录：请修改口令')
    const inputs = w.findAll('.login-card input')
    expect(inputs.length).toBe(3)
    await inputs[1].setValue('NewPass123'); await inputs[2].setValue('Different1')
    await w.find('form').trigger('submit'); await settle()
    expect(w.text()).toContain('两次输入的新口令不一致')
    expect(calls.some((c) => c.path === '/auth/password')).toBe(false)
    await inputs[2].setValue('NewPass123')
    await w.find('form').trigger('submit'); await settle()
    expect(calls.find((c) => c.path === '/auth/password')!.body).toEqual({ old_password: 'Init1234', new_password: 'NewPass123' })
    expect(token.get()).toBeNull()
    expect(w.text()).toContain('账号登录')
  })
})

describe('弹层', () => {
  const host = () => mount(DialogHost, { attachTo: document.body })
  it('表单：校验不过就地提示不关闭；通过后返回值；Esc / 取消返回 null', async () => {
    const w = host()
    const p = openForm({ title: '押金', fields: [{ key: 'd', label: '日期', type: 'date', required: true }] })
    await settle()
    await w.find('.btn-p').trigger('click')
    expect(w.find('.form-err').text()).toBe('请填写「日期」')
    await w.find('input').setValue('2026-12-04')
    await w.find('.btn-p').trigger('click')
    expect(await p).toEqual({ d: '2026-12-04' })
    const p2 = openForm({ title: 't', fields: [] })
    await settle()
    await w.find('.btn-o').trigger('click')
    expect(await p2).toBeNull()
  })
  it('字段按 section 分组显示小标题，值照常提交', async () => {
    const w = host()
    const p = openForm({ title: '规则', fields: [
      { key: 'm', label: '首签月数', section: '中介费规则', value: '1.5' },
      { key: 'r', label: '续约比例', section: '中介费规则', value: '50' },
      { key: 'd', label: '首签天数', section: '招商服务费规则', value: '45' },
    ] })
    await settle()
    expect(w.findAll('.f-sec').map((x) => x.text())).toEqual(['中介费规则', '招商服务费规则'])
    expect(w.findAll('.f-grid').length).toBe(2)
    await w.find('.btn-p').trigger('click')
    expect(await p).toEqual({ m: '1.5', r: '50', d: '45' })
  })
  it('formAction：服务端报错 → 弹层保持并显示原因、内容不丢；改正后成功关闭并提示', async () => {
    const w = host()
    let n = 0
    const p = formAction({ title: '新增客户', fields: [{ key: 'name', label: '名称', required: true }] },
      async (v) => { n++; if (n === 1) throw new (await import('../api/client')).ApiError(422, 'X', '公司客户须填写统一社会信用代码'); return { ok: v.name } }, '已创建')
    await settle()
    await w.find('input').setValue('甲公司')
    await w.find('.btn-p').trigger('click'); await settle()
    expect(w.find('.form-err').text()).toBe('公司客户须填写统一社会信用代码')
    expect((w.find('input').element as HTMLInputElement).value).toBe('甲公司')
    expect(dialog.form).not.toBeNull()
    await w.find('.btn-p').trigger('click'); await settle()
    expect(await p).toEqual({ ok: '甲公司' })
    expect(dialog.form).toBeNull()
    expect(dialog.toast).toBe('已创建')
  })
  it('扣项行：添加 / 删除 / 返回非空行；缺依据被拦', async () => {
    const w = host()
    const p = openForm({ title: '押金', fields: [], rows: { key: 'items', title: '扣项', requiredWhenUsed: ['basis'], columns: [{ key: 'item', label: '项目' }, { key: 'basis', label: '依据' }] } })
    await settle()
    await w.find('.lnk').trigger('click'); await w.find('.lnk').trigger('click')
    const ins = w.findAll('.f-grid input')
    await ins[0].setValue('清洁费')
    await w.find('.btn-p').trigger('click')
    expect(w.find('.form-err').text()).toBe('扣项第 1 行：请填写「依据」')
    await ins[1].setValue('BL-1')
    await w.findAll('.f-grid .x')[1].trigger('click') // 删除空行
    await w.find('.btn-p').trigger('click')
    expect(await p).toEqual({ items: [{ item: '清洁费', basis: 'BL-1' }] })
  })
  it('确认框', async () => {
    const w = host()
    const p = confirmBox('确认？', true)
    await settle()
    expect(w.text()).toContain('确认？')
    await w.find('.btn-w').trigger('click')
    expect(await p).toBe(true)
  })
  it('输入内容按文本渲染（不解析 HTML）', async () => {
    const w = host()
    void openForm({ title: '<img src=x onerror=1>', fields: [{ key: 'a', label: '<b>x</b>', value: '<img src=y>' }] })
    await settle()
    expect(w.find('img').exists()).toBe(false)
    expect(w.find('.t').text()).toContain('<img')
  })
})

describe('合同目录', () => {
  const rows = [
    { contract_no: 'C-1', tenant: '甲', unit_summary: '3|A|1203', area: 168, monthly_rent: 12775, rent_start: '2026-05-01', end_date: '2029-04-30', lc: 'leasing', ner: 2.49, concession_rate: 0.053, unit_price_contract: 2.5, unit_price_concession: 2.49, unit_price_cost: 2.3, unit_price_actual: null },
    { contract_no: 'C-2', tenant: '乙', unit_summary: '3|A|1204', area: 80, monthly_rent: 5000, rent_start: '2026-05-01', end_date: '2029-04-30', lc: 'leasing', ner: 2.1, concession_rate: 0.131, unit_price_contract: 2.1, unit_price_concession: 2.1, unit_price_cost: 2, unit_price_actual: 1.95 },
  ]
  it('列表、四级单价、面积合计摘要；筛选走服务端查询；点行进详情', async () => {
    const calls = mockApi({ ...common, 'GET /contracts': () => ({ items: rows, total: 2, summary: { area: 248, by_lc: { leasing: 2 } } }) })
    const { w, router } = await mountApp('/contracts')
    expect(w.findAll('.main .tb tbody tr').length).toBe(2)
    // 表头：合同号→合同编号；删除月租金/让利（不含税）；新增四级单价
    const ths = w.findAll('.main .tb thead th').map((th) => th.text())
    expect(ths).toEqual(['合同编号', '承租人', '房号', '面积 ㎡', '合同单价', '让利单价', '成本单价', '实际单价', '起租日', '到期日', '状态', '操作'])
    expect(w.text()).not.toContain('月租金')
    expect(w.text()).not.toContain('让利（不含税）')
    // 面积合计基于计租面积（summary.area=248）
    expect(w.text()).toContain('在租 2 · 已到期 0 · 退租中 0 · 已终止 0 ｜ 面积合计 248 ㎡')
    // 四级单价展示（元/㎡·天，4 位小数；空值 —）
    expect(w.text()).toContain('¥2.5000')
    expect(w.text()).toContain('¥2.4900')
    expect(w.text()).toContain('¥2.3000')
    expect(w.text()).toContain('¥1.9500')
    await w.findAll('.filters select')[0].setValue('terminated')
    await settle()
    expect(calls.filter((c) => c.path.startsWith('/contracts?')).pop()!.path).toContain('status=terminated')
    await w.findAll('.main .tb tbody tr')[0].trigger('click')
    await vi.waitFor(() => expect(router.currentRoute.value.fullPath).toBe('/contracts/C-1'))
  })
})

describe('应收台账与登记收款', () => {
  const bill = (no: string, due: string, out: number) => ({ bill_no: no, contract_id: 'C-1', tenant: '甲', cat: '房租', due_date: due, period_from: due, period_to: due, amount: 100, received: 100 - out, outstanding: out, bill_status: out > 0 ? 'overdue' : 'paid', overdue_days: out > 0 ? 9 : 0 })
  it('汇总与账龄；按到期日先后分配；逐张核销带不同幂等键；超额被拦', async () => {
    const items = [bill('L', '2026-08-05', 100), bill('E', '2026-05-05', 100), bill('P', '2026-02-05', 0)]
    const calls = mockApi({ ...common, 'GET /receivables': () => ({ items, total: 3, totals: {} }), 'POST /receivables/*': () => ({}) })
    const { w } = await mountApp('/ledger')
    const kpi = w.findAll('.kpi .v').map((e) => e.text())
    expect(kpi.slice(0, 3)).toEqual(['¥300.00', '¥100.00', '¥200.00'])
    // 表头：应收编号为第一列，已删「收款账号 / 税率」，共 12 列
    const heads = w.findAll('.mx-wrap table.tb thead th').map((th) => th.text())
    expect(heads).toEqual(['应收编号', '合同', '承租人', '合作主体', '应付日', '期间', '科目', '应收（不含税）', '已收（不含税）', '未收（不含税）', '状态', '操作'])
    expect(heads).not.toContain('收款账号')
    expect(heads.some((h) => h.includes('税率'))).toBe(false)
    expect(w.findAll('.mx-wrap table.tb tbody tr')[0].findAll('td')[0].text()).toBe('L')
    // 总计行留在表内 tfoot：7 + 3 + 2 = 12 列，金额与应收/已收/未收列一一对齐
    const totalCells = w.findAll('.mx-wrap table.tb tfoot tr td')
    expect(totalCells.map((td) => td.attributes('colspan'))).toEqual(['7', undefined, undefined, undefined, '2'])
    expect(totalCells.slice(1, 4).map((td) => td.text())).toEqual(['¥300.00', '¥100.00', '¥200.00'])
    const links = w.findAll('tbody .op .lnk').map((l) => l.text())
    expect(links.filter((t) => t === '核销').length).toBe(2) // 已核销行无入口
    await w.findAll('.pagehead .btn').find((b) => b.text().includes('登记收款'))!.trigger('click')
    await settle()
    const boxes = w.findAll('.bill input[type=checkbox]')
    expect(boxes.length).toBe(2)
    await boxes[0].setValue(true); await boxes[1].setValue(true)
    const amount = w.findAll('.modal .f-grid input')[1]
    await amount.setValue('9999')
    await w.findAll('.modal .btn-p').find((b) => b.text() === '保存')!.trigger('click'); await settle()
    expect(dialog.toast).toContain('超过所选账单未收合计')
    await amount.setValue('150')
    expect(w.findAll('.modal table.tb tbody tr').map((r) => r.text())).toEqual([expect.stringContaining('¥100.00'), expect.stringContaining('¥50.00')])
    await w.findAll('.modal .btn-p').find((b) => b.text() === '保存')!.trigger('click'); await settle()
    const posts = calls.filter((c) => c.method === 'POST' && c.path.startsWith('/receivables/'))
    expect(posts.map((c) => [c.path, c.body.amount])).toEqual([['/receivables/E/write-off', 100], ['/receivables/L/write-off', 50]])
    expect(posts[0].headers['Idempotency-Key']).toBeTruthy()
    expect(posts[0].headers['Idempotency-Key']).not.toBe(posts[1].headers['Idempotency-Key'])
    expect(dialog.toast).toContain('已部分核销 ¥150.00')
  })

  it('行内核销：单一入口，弹窗预填未收余额，可改小作部分核销，强校验不超过未收余额', async () => {
    const items = [bill('L', '2026-08-05', 100), bill('P', '2026-02-05', 0)]
    const calls = mockApi({ ...common, 'GET /receivables': () => ({ items, total: items.length, totals: {} }),
      'POST /receivables/*': () => ({}) })

    // 全额核销：金额默认带入未收余额（可编辑）
    let { w } = await mountApp('/ledger')
    await w.findAll('tbody .op .lnk').find((l) => l.text() === '核销')!.trigger('click'); await settle()
    let spec = dialog.form!.spec
    expect(spec.title).toContain('核销')
    expect(spec.titleNoWrap).toBe(true)
    expect(spec.fields.every((f) => f.full)).toBe(true) // 每个字段独占一行
    expect(w.find('.modal .m-head').classes()).toContain('no-wrap-title')
    expect(spec.fields.map((f) => f.key)).toEqual(['amount', 'paid_date', 'voucher_no', 'remark'])
    expect(spec.fields[0].value).toBe('100.00')
    expect(spec.fields[0].disabled).not.toBe(true)
    expect(spec.fields[0].max).toBe(100)
    let v = { amount: '100', paid_date: '2026-12-13', voucher_no: 'BK-9', remark: '结清' }
    expect(await spec.onSubmit!(v)).toBeUndefined()
    expect(calls.find((c) => c.path === '/receivables/L/write-off')!.body)
      .toEqual({ amount: 100, paid_date: '2026-12-13', voucher_no: 'BK-9', remark: '结清' })
    dialog.form!.resolve(v); await settle()
    expect(dialog.toast).toContain('已核销')

    // 部分核销：同一入口，金额改小即可
    document.body.innerHTML = ''
    ;({ w } = await mountApp('/ledger'))
    await w.findAll('tbody .op .lnk').find((l) => l.text() === '核销')!.trigger('click'); await settle()
    spec = dialog.form!.spec
    v = { amount: '40', paid_date: '2026-12-13', voucher_no: '', remark: '首付' }
    expect(await spec.onSubmit!(v)).toBeUndefined()
    expect(calls.filter((c) => c.path === '/receivables/L/write-off').pop()!.body.amount).toBe(40)
    dialog.form!.resolve(v); await settle()
    expect(dialog.toast).toContain('已核销')

    // 超额：弹窗就地校验拦截，不发请求
    const before = calls.filter((c) => c.path.startsWith('/receivables/')).length
    await w.findAll('tbody .op .lnk').find((l) => l.text() === '核销')!.trigger('click'); await settle()
    v = { amount: '100.01', paid_date: '2026-12-13', voucher_no: '', remark: '' }
    expect(validateValues(dialog.form!.spec, v)).toContain('不得超过')
    expect(calls.filter((c) => c.path.startsWith('/receivables/')).length).toBe(before)
  })

  it('KPI 卡片标注筛选内容，并随筛选联动', async () => {
    const items = [bill('L', '2026-08-05', 100), bill('E', '2026-05-05', 100), bill('P', '2026-02-05', 0)]
    mockApi({ ...common, 'GET /receivables': () => ({ items, total: 3, totals: {} }) })
    const { w } = await mountApp('/ledger')
    const kpis = () => w.findAll('.kpi .lf').map((e) => e.text())
    // 无筛选：4 张卡片均显示「全部账单」
    expect(kpis()).toEqual(['全部账单', '全部账单', '全部账单', '全部账单'])

    const sels = w.findAll('.filters select')
    expect(sels.length).toBe(6)
    await sels[0].setValue('2026')   // 年度
    await sels[1].setValue('08')     // 月份
    await sels[3].setValue('overdue')// 状态
    await settle()
    // 每张卡片都标注生效的筛选项
    expect(kpis().every((t) => t.startsWith('筛选：') && t.includes('2026 年') && t.includes('08 月') && t.includes('逾期'))).toBe(true)
    // KPI 数值同步联动：只剩 8 月那张逾期账单，应收 ¥100.00
    expect(w.findAll('.kpi .v').map((e) => e.text())[0]).toBe('¥100.00')

    // 追加科目与搜索关键词，摘要继续叠加
    await sels[2].setValue('房租')
    await w.find('.filters input').setValue('甲')
    await settle()
    expect(kpis()[0]).toContain('房租')
    expect(kpis()[0]).toContain('甲')

    // 清空筛选恢复「全部账单」
    for (const s of w.findAll('.filters select')) await s.setValue('')
    await w.find('.filters input').setValue('')
    await settle()
    expect(kpis()).toEqual(['全部账单', '全部账单', '全部账单', '全部账单'])
  })
})

describe('退租管理', () => {
  const ex = (o: any = {}) => ({ no: 'TZ-1', contract_id: 'C-1', reason: 'early', status: 'active', step: 3, done: [1, 2], prev_lc: 'leasing', planned_exit_date: '2027-03-31', actual_exit_date: null, ...o })
  const base = (e: any) => ({ ...common, 'GET /exits': () => ({ items: [e], total: 1 }),
    'GET /contracts': () => ({ items: [{ contract_no: 'C-9', tenant: '丙', unit_summary: '3|A|1205', lc: 'expired' }, { contract_no: 'C-1', tenant: '甲', unit_summary: '3|A|1203', lc: 'leasing' }], total: 2, summary: {} }) })

  it('选中进行中的单据：八步进度与「完成第 N 步」；确认后调接口并刷新', async () => {
    const calls = mockApi({ ...base(ex()), 'POST /exits/*': () => ({}) })
    const { w } = await mountApp('/exits')
    expect(w.text()).toContain('进行中 1 张（提前退租 1 · 到期退租 0 · 违约清退 0）')
    expect(w.findAll('.steps .st').length).toBe(8)
    expect(w.text()).toContain('当前第 3 步 / 共 8 步 · 协商签署')
    await w.find('.wiz-foot .btn-p')!.trigger('click')
    expect(w.text()).toContain('当前第 4 步 / 共 8 步 · 现场验收')
    const doStep = w.findAll('.card .btn-s').find((b) => b.text().startsWith('完成第'))!
    expect(doStep.text()).toBe('完成第 3 步「协商签署」')
    await doStep.trigger('click'); await settle()
    dialog.confirm!.resolve(true); await settle()
    expect(calls.find((c) => c.path === '/exits/TZ-1/steps/3/complete')).toBeTruthy()
    expect(calls.filter((c) => c.path.startsWith('/exits?')).length).toBeGreaterThan(1) // 办完刷新
  })

  it('服务端闸门：押金未结算不得完成第 6 步，原样提示并刷新', async () => {
    mockApi({ ...base(ex({ step: 6, done: [1, 2, 3, 4, 5] })), 'POST /exits/*': () => new Response(JSON.stringify({ code: 'CONFLICT', message: '押金未结算，不得进入押金处理完成' }), { status: 409 }) })
    const { w } = await mountApp('/exits')
    await w.findAll('.card .btn-s').find((b) => b.text().startsWith('完成第'))!.trigger('click'); await settle()
    dialog.confirm!.resolve(true); await settle()
    expect(dialog.toast).toBe('押金未结算，不得进入押金处理完成')
  })

  it('发起退租：合同下拉；已到期合同默认「到期退租」；服务端拒绝则弹层保持', async () => {
    mockApi({ ...base(ex({ status: 'done' })), 'POST /exits': () => new Response(JSON.stringify({ code: 'ILLEGAL', message: '须从「在租」状态的合同发起' }), { status: 409 }) })
    const { w } = await mountApp('/exits')
    const host = mount(DialogHost, { attachTo: document.body })
    await w.find('.pagehead .btn-p').trigger('click'); await settle()
    expect(dialog.form!.spec.fields[0].options!.map((o) => o.value)).toEqual(['C-9', 'C-1'])
    expect(dialog.form!.spec.fields[1].value).toBe('expiry')
    await host.find('.btn-p').trigger('click'); await settle()
    expect(host.find('.form-err').text()).toBe('须从「在租」状态的合同发起')
    expect(dialog.form).not.toBeNull()
  })

  it('已结束的单据只读，无办理按钮', async () => {
    mockApi(base(ex({ status: 'done', done: [1, 2, 3, 4, 5, 6, 7, 8] })))
    const { w } = await mountApp('/exits')
    await settle()
    expect(w.findAll('.card .btn-s').length).toBe(0)
  })
})

describe('提醒中心', () => {
  it('「全部标为已读」接口返回 204 也会刷新；规则开关调用 PUT', async () => {
    let unread = 2
    const calls = mockApi({ ...common, 'GET /reminders/rules': () => [{ code: 'OVERDUE', name: '逾期催收', lead_days: [1, 15], channels: ['站内'], enabled: true }],
      'GET /reminders': () => ({ items: [{ id: 1, category: '逾期', title: 'T', ref_type: 'bill', ref_id: 'B', read: unread === 0, fire_date: '2026-12-04' }], unread, total: 1 }),
      'POST /reminders/read-all': () => { unread = 0; return undefined }, 'PUT /reminders/rules/*': () => ({}),
      'GET /auth/me': () => ME(['contract.view:full', 'reminder.rule_manage:full']) })
    const { w } = await mountApp('/reminders')
    expect(w.text()).toContain('未读 2 条')
    await w.findAll('.pagehead .btn').find((b) => b.text() === '全部标为已读')!.trigger('click'); await settle()
    expect(w.text()).toContain('未读 0 条')
    await w.find('.card.t tbody .badge').trigger('click'); await settle()
    expect(calls.find((c) => c.method === 'PUT')).toMatchObject({ path: '/reminders/rules/OVERDUE', body: { enabled: false } })
  })
})

describe('系统管理 · 权限矩阵', () => {
  it('点击单元格三态循环并高亮未保存；保存须填原因并按角色 PUT；放弃修改还原', async () => {
    const roles = [{ role_id: 1, name: '决策人', is_system: false, description: '', member_count: 0 }, { role_id: 5, name: '系统管理员', is_system: true, description: '', member_count: 1 }]
    const perms = (lv: string) => ({ items: [{ code: 'contract.view', name: '合同 · 查看', level: lv, need_2fa: false, sensitive: false }] })
    const calls = mockApi({ ...common, 'GET /auth/me': () => ME(['user.view:full', 'role.manage:full', 'user.manage:full']),
      'GET /admin/users': () => ({ items: [], total: 0 }), 'GET /admin/roles': () => ({ items: roles }),
      'GET /admin/roles/1/permissions': () => perms('read'), 'GET /admin/roles/5/permissions': () => perms('full'),
      'GET /admin/audit-logs': () => ({ items: [], total: 0 }), 'PUT /admin/roles/*': () => ({}) })
    const { w } = await mountApp('/admin')
    expect(w.findAll('.tabs .t').map((t) => t.text())).not.toContain('字典')
    await w.findAll('.tabs .t').find((t) => t.text() === '角色与权限')!.trigger('click')
    const cell = w.findAll('.perm-cell')[0]

    expect(cell.text()).toBe('○')
    await cell.trigger('click')
    expect(cell.text()).toBe('●')
    expect(w.find('.warnbar').text()).toContain('有 1 项权限变更未保存')
    await w.findAll('.btn').find((b) => b.text() === '放弃修改')!.trigger('click')
    expect(w.findAll('.perm-cell')[0].text()).toBe('○')
    await w.findAll('.perm-cell')[0].trigger('click')
    await w.findAll('.btn-p').find((b) => b.text() === '保存变更')!.trigger('click'); await settle()
    expect(dialog.form!.spec.fields[0]).toMatchObject({ key: 'reason', required: true })
    const host = mount(DialogHost, { attachTo: document.body })
    await settle()
    await host.find('input').setValue('需新建合同')
    await host.find('.btn-p').trigger('click'); await settle()
    expect(calls.find((c) => c.method === 'PUT')).toMatchObject({ path: '/admin/roles/1/permissions', body: { items: [{ code: 'contract.view', level: 'full' }], reason: '需新建合同' } })
  })

  it('权限矩阵包含基础数据权限项，可按角色授权', async () => {
    const roles = [{ role_id: 1, name: '决策人', is_system: false, description: '', member_count: 0 }]
    const perms = () => ({ items: [
      { code: 'contract.view', name: '合同 · 查看', level: 'full', need_2fa: false, sensitive: false },
      { code: 'master.manage', name: '基础数据 · 查看 / 维护', level: 'none', need_2fa: true, sensitive: true },
    ] })
    const calls = mockApi({ ...common, 'GET /auth/me': () => ME(['user.view:full', 'role.manage:full']),
      'GET /admin/users': () => ({ items: [], total: 0 }), 'GET /admin/roles': () => ({ items: roles }),
      'GET /admin/roles/1/permissions': perms, 'GET /admin/audit-logs': () => ({ items: [], total: 0 }),
      'PUT /admin/roles/*': () => ({}) })
    const { w } = await mountApp('/admin')
    await w.findAll('.tabs .t').find((t) => t.text() === '角色与权限')!.trigger('click')

    const row = w.findAll('tbody tr').find((tr) => tr.text().includes('master.manage'))!
    expect(row.text()).toContain('基础数据 · 查看 / 维护')
    const cell = row.findAll('.perm-cell')[0]
    expect(cell.text()).toBe('—')
    await cell.trigger('click'); await settle()
    await w.findAll('.btn-p').find((b) => b.text() === '保存变更')!.trigger('click'); await settle()
    expect(dialog.form!.spec.fields[0]).toMatchObject({ key: 'reason', required: true })
    const host = mount(DialogHost, { attachTo: document.body }); await settle()
    await host.find('input').setValue('决策人只读基础数据')
    await host.find('.btn-p').trigger('click'); await settle()
    expect(calls.find((c) => c.method === 'PUT')).toMatchObject({
      path: '/admin/roles/1/permissions',
      body: { items: [{ code: 'master.manage', level: 'read' }], reason: '决策人只读基础数据' },
    })
  })

  it('系统管理员可新增 / 编辑 / 删除角色，内置角色不可删除', async () => {
    const roles = [{ role_id: 1, name: '决策人', is_system: false, description: '', max_data_scope: '本部门', member_count: 0 }, { role_id: 5, name: '系统管理员', is_system: true, description: '', max_data_scope: '全部', member_count: 1 }]
    const perms = () => ({ items: [{ code: 'contract.view', name: '合同 · 查看', level: 'read', need_2fa: false, sensitive: false }] })
    const calls = mockApi({ ...common, 'GET /auth/me': () => ME(['user.view:full', 'role.manage:full']),
      'GET /admin/users': () => ({ items: [], total: 0 }), 'GET /admin/roles': () => ({ items: roles }),
      'GET /admin/roles/1/permissions': perms, 'GET /admin/roles/5/permissions': perms,
      'GET /admin/audit-logs': () => ({ items: [], total: 0 }),
      'POST /admin/roles': () => ({ role_id: 9, name: '新角色', member_count: 0 }),
      'PUT /admin/roles/*': () => ({}), 'DELETE /admin/roles/*': () => undefined })
    const { w } = await mountApp('/admin')
    await w.findAll('.tabs .t').find((t) => t.text() === '角色与权限')!.trigger('click')

    const cards = w.findAll('.rc')
    expect(cards.length).toBe(2)
    const sysCard = cards[1]
    expect(sysCard.findAll('button').find((b) => b.text() === '删除')!.attributes('disabled')).toBeDefined()
    expect(cards[0].findAll('button').find((b) => b.text() === '删除')!.attributes('disabled')).toBeUndefined()

    const host = () => w.findComponent(DialogHost)

    await w.findAll('.btn').find((b) => b.text() === '＋ 新增角色')!.trigger('click')
    await settle()
    const inputs = host().findAll('input')
    await inputs[0].setValue('资产运营')
    await inputs[inputs.length - 1].setValue('新增角色')
    await host().find('select').setValue('本部门')
    await host().find('.btn-p').trigger('click'); await settle()
    expect(calls.find((c) => c.method === 'POST' && c.path === '/admin/roles')!.body).toMatchObject({ name: '资产运营', reason: '新增角色' })

    const cards2 = w.findAll('.rc')
    await cards2[0].findAll('button').find((b) => b.text() === '编辑')!.trigger('click')
    await settle()
    expect(host().findAll('input')[0].attributes('disabled')).toBeUndefined()
    const editInputs = host().findAll('input')
    await editInputs[editInputs.length - 1].setValue('改名')
    await host().find('.btn-p').trigger('click'); await settle()
    expect(calls.find((c) => c.method === 'PUT' && c.path === '/admin/roles/1')!.body).toMatchObject({ reason: '改名' })

    const cards3 = w.findAll('.rc')
    await cards3[0].findAll('button').find((b) => b.text() === '删除')!.trigger('click')
    await settle()
    await host().find('input').setValue('清理角色')
    await host().find('.btn-w').trigger('click'); await settle()
    expect(calls.find((c) => c.method === 'DELETE' && c.path === '/admin/roles/1')!.body).toMatchObject({ reason: '清理角色' })
  })
})

describe('新建合同向导', () => {
  const billingMocks = {
    'GET /entities': () => ({ items: [{ id: 1, legal_entity: '星辰置业', credit_code: '91310000MA1K88888X', tax_point: 6, is_valid: true }] }),
    'GET /bank-accounts': () => ({ items: [{ id: 1, entity_id: 1, bank: '招商银行', account_no: '**** 0801', account_tail: '0801', is_default: true, is_valid: true }] }),
    'GET /tax-rates': () => ({ items: [{ id: 1, label: '增值税 6%', rate: 6, is_valid: true }] }),
  }
  const wizardMocks = { ...common, ...billingMocks, 'GET /tenants': () => ({ items: [] }), 'GET /pay-terms': () => ({ items: [] }) }

  it('第 1 步合作主体：主体 / 账号 / 税率 / 是否开票，并带出默认值', async () => {
    mockApi(wizardMocks)
    const { w } = await mountApp('/contracts/new')
    expect(w.findAll('.steps .st')[0].text()).toContain('合作主体')
    const text = w.text()
    expect(text).toContain('第 1 步 · 合作主体')
    for (const label of ['合作主体', '收款账号', '适用税率', '是否开票']) expect(text).toContain(label)
    const selects = w.find('.f-grid').findAll('select')
    expect(selects.length).toBeGreaterThanOrEqual(4)
    expect((selects[0].element as HTMLSelectElement).value).toBe('1')
    expect((selects[1].element as HTMLSelectElement).value).toBe('1')
    expect((selects[2].element as HTMLSelectElement).value).toBe('1')
    expect((selects[3].element as HTMLSelectElement).value).toBe('true')
    // 不开票 → 适用税率固定 0%，税率选择框禁用
    await selects[3].setValue('false'); await settle()
    const rateSel = w.find('.f-grid').findAll('select')[2]
    expect((rateSel.element as HTMLSelectElement).disabled).toBe(true)
    expect(w.find('.f-grid').findAll('select')[2].text()).toContain('0%（不开票）')
  })

  it('第 4 步为日期，三段 3 列对齐且只保留指定日期', async () => {
    mockApi(wizardMocks)
    const { w } = await mountApp('/contracts/new')
    expect(w.findAll('.steps .st')[3].text()).toContain('日期')
    await w.findAll('.steps .st')[3].trigger('click'); await settle()
    const step4 = w.findAll('.card').find((c) => c.text().includes('第 4 步 · 日期'))!
    const step4Text = step4.text()
    expect(step4Text).toContain('第 4 步 · 日期')
    for (const h of ['合同期限', '租赁期限', '物业期限']) expect(step4Text).toContain(h)
    for (const label of ['签约日', '生效日', '到期日', '免租日起', '免租日止', '起租日（默认=免租日+1）', '起算日（默认=生效日）']) expect(step4Text).toContain(label)
    // 第 4 步内不再填写这些字段（数据模型 / 提交载荷 / 合同详情仍保留）
    for (const label of ['交付日', '验收完成日', '装修期起', '装修期止', '物业到期日', '免租性质 / 追回口径']) expect(step4Text).not.toContain(label)
    // 三段均为 3 列布局，列宽对齐；每段日期各占一行
    const grids = step4.findAll('.f-grid')
    expect(grids.length).toBe(3)
    for (const g of grids) expect(g.attributes('style')).toContain('repeat(3,1fr)')
    expect(grids.map((g) => g.findAll('input').length)).toEqual([3, 3, 1])
    // 物业起算日必填，默认跟随生效日
    expect(step4.findAll('label').find((l) => l.text().includes('起算日'))!.text()).toContain('*')
    await w.findAll('input[type=date]')[1].setValue('2026-05-01')
    await settle()
    expect((w.findAll('input[type=date]')[6].element as HTMLInputElement).value).toBe('2026-05-01')
  })

  it('第 5 步租金与优惠：拆为租金 / 物业费 / 优惠方式三块', async () => {
    mockApi(wizardMocks)
    const { w } = await mountApp('/contracts/new')
    expect(w.findAll('.steps .st')[4].text()).toContain('租金与优惠')
    await w.findAll('.steps .st')[4].trigger('click'); await settle()
    const text = w.text()
    expect(text).toContain('第 5 步 · 租金与优惠')
    for (const label of ['租金', '物业费', '优惠方式']) expect(text).toContain(label)
    for (const label of ['季度租金（元/季，不含税）', '计租面积（㎡，房源带入不可修改）', '合同面积（㎡）', '每年递增（%）', '递增基数', '付款方式 / 押金',
      '物业费（元/㎡·月，不含税）', '计算面积（㎡）', '月物业费（不含税，自动计算）']) expect(text).toContain(label)
    expect(text).not.toContain('同计租面积')
    const rentInput = w.findAll('label').find((l) => l.text().includes('计租面积'))!.element.parentElement!.querySelector('input') as HTMLInputElement
    const contractInput = w.findAll('label').find((l) => l.text() === '合同面积（㎡）')!.element.parentElement!.querySelector('input') as HTMLInputElement
    const feeInput = w.findAll('label').find((l) => l.text() === '物业费（元/㎡·月，不含税）')!.element.parentElement!.querySelector('input') as HTMLInputElement
    const calcInput = w.findAll('label').find((l) => l.text() === '计算面积（㎡）')!.element.parentElement!.querySelector('input') as HTMLInputElement
    expect(rentInput.readOnly).toBe(true)
    expect(contractInput.readOnly).toBe(false)
    expect(contractInput.getAttribute('inputmode')).toBe('decimal')
    expect(feeInput.value).toBe('8')                 // 物业费预填 8
    contractInput.value = '165.5'; contractInput.dispatchEvent(new Event('input')); await settle()
    expect(calcInput.value).toBe('165.5')            // 计算面积预填 = 合同面积
    await w.findAll('.steps .st')[5].trigger('click'); await settle()
    expect(w.text()).toContain('¥1,324.00')
    expect(text).toContain('租金应收取第 4 步')
    expect(text).toContain('实时测算')
    // 实时测算只校验 8 项齐备条件：不因合作主体 / 客户 / 房号缺失而阻断
    const calcText = w.find('.calc').text()
    expect(calcText).toContain('请先补齐以下必填项，齐备后自动测算')
    expect(calcText).toContain('齐备条件：生效日 · 到期日 · 起租日 · 起算日 · 季度租金 · 合同面积')
    for (const label of ['请填写生效日', '请填写到期日', '请填写起租日', '请填写起算日', '请填写季度租金']) expect(calcText).toContain(label)
    expect(calcText).not.toContain('请选择客户')
    expect(w.findAll('.calc .badge.b-bad').length).toBeGreaterThan(0)
    // 押金说明与标签同字号
    const depositHint = w.findAll('span').find((el) => el.text().startsWith('押金（不含税）='))!
    expect(depositHint.attributes('style')).toContain('font-size: 11.5px')
  })

  it('交付日已从日期步骤移除，实时测算只受保留日期影响', async () => {
    sessionStorage.removeItem('rental-lcm:contract-wizard-draft')
    const quoteStub = {
      list_price: 3.2877, monthly_rent: 10000, total_receivable: 360000, total_concession: 0,
      ner: 3.2877, concession_rate: 0, warn: null, total_days: 1096, yearly: [], concession_items: [],
      rent_receivable: 360000, rent_concession: 0, free_rent_amount: 0, free_rent_days: 0,
      prop_monthly: 0, prop_receivable: 0, prop_concession: 0, prop_days: 0, net_total: 360000,
    }
    const calls = mockApi({
      ...common, ...billingMocks,
      'GET /tenants': () => ({ items: [{ tenant_id: 'T-1', name: '客户甲', kyc_status: '通过', source_channel: '直客' }] }),
      'GET /units': () => [{ unit_id: 'U1', rent_area: 100, unit_status: '空置' }],
      'POST /quotes/calc': () => quoteStub,
    })
    const { w } = await mountApp('/contracts/new')
    // 选客户、选房源
    await w.findAll('.steps .st')[1].trigger('click'); await settle()
    await w.find('tbody .row-click').trigger('click'); await settle()
    await w.findAll('.steps .st')[2].trigger('click'); await settle()
    // 客户行与房源行都在 DOM 中（v-show 隐藏），房源行是第二个可点击行
    await w.findAll('tbody .row-click')[1].trigger('click'); await settle()
    // 填齐测算所需字段（日期顺序：签约 / 生效 / 到期 / 免租起 / 免租止 / 起租 / 物业起算）
    await w.findAll('.steps .st')[3].trigger('click'); await settle()
    const dates = w.findAll('input[type=date]')
    expect(dates.length).toBe(7)
    await dates[0].setValue('2026-10-20')
    await dates[1].setValue('2026-10-25')
    await dates[2].setValue('2030-01-31')
    await dates[5].setValue('2027-02-01')
    await settle()
    await w.findAll('.steps .st')[4].trigger('click'); await settle()
    await w.find('input[placeholder="如 114062.5"]').setValue('30000')
    // 合同面积为测算齐备条件；录入后计算面积自动预填同值，物业费已默认 8
    const contractInput = w.findAll('label').find((l) => l.text() === '合同面积（㎡）')!.element.parentElement!.querySelector('input') as HTMLInputElement
    contractInput.value = '100'; contractInput.dispatchEvent(new Event('input')); await settle()
    const calcInput = w.findAll('label').find((l) => l.text() === '计算面积（㎡）')!.element.parentElement!.querySelector('input') as HTMLInputElement
    expect((calcInput as HTMLInputElement).value).toBe('100')
    await new Promise((r) => setTimeout(r, 400)); await settle()
    const calcCount = () => calls.filter((c) => c.path === '/quotes/calc').length
    expect(calcCount()).toBe(1)
    expect(w.find('.calc').text()).not.toContain('交付日')
    // 交付日已无输入项；保留的生效日变化仍正常触发重算
    await w.findAll('.steps .st')[3].trigger('click'); await settle()
    expect(w.text()).not.toContain('交付日')
    await w.findAll('input[type=date]')[1].setValue('2026-11-01')
    await new Promise((r) => setTimeout(r, 400)); await settle()
    expect(calcCount()).toBe(2)
    sessionStorage.removeItem('rental-lcm:contract-wizard-draft')
  })
})

describe('新建合同 · 未保存填写的本地暂存', () => {
  const draftMocks = {
    ...common,
    'GET /entities': () => ({ items: [{ id: 1, legal_entity: '星辰置业', tax_point: 6, is_valid: true }] }),
    'GET /bank-accounts': () => ({ items: [{ id: 1, entity_id: 1, account_no: '**** 0801', is_default: true, is_valid: true }] }),
    'GET /tax-rates': () => ({ items: [{ id: 1, label: '增值税 6%', rate: 6, is_valid: true }] }),
    'GET /tenants': () => ({ items: [] }), 'GET /pay-terms': () => ({ items: [] }),
  }
  const KEY = 'rental-lcm:contract-wizard-draft'
  const draftState = () => ({
    billing: { entityId: 1, accountId: 1, taxRateId: 1, needInvoice: true },
    tenant: null, units: [],
    dates: { sign_date: '2026-05-01', effective_date: '2026-05-02', rent_start: '2026-05-02', end_date: '2027-05-01' },
    quarterly: 12345, contractArea: 88.88, escalationPct: 0, escalationBase: '上一年度租金',
    propertyUnitPrice: 8, propertyArea: null, chips: [], freeMode: 'front_zero', propFreeMode: 'front_zero',
    payTerms: '押三付三', depositMonths: 3,
  })
  const putDraft = () => sessionStorage.setItem(KEY, JSON.stringify({
    step: 5, state: draftState(), texts: { quarterly: '12,345', propertyArea: '', contractArea: '88.88' }, savedAt: Date.now(),
  }))

  it('改动后防抖 300ms 写入暂存，立刻不写', async () => {
    mockApi(draftMocks)
    const { w } = await mountApp('/contracts/new')
    await settle()
    await w.findAll('.steps .st')[1].trigger('click')
    await settle()
    expect(sessionStorage.getItem(KEY)).toBeNull()
    await new Promise((r) => setTimeout(r, 360))
    const raw = sessionStorage.getItem(KEY)
    expect(raw).toBeTruthy()
    expect(JSON.parse(raw!).step).toBe(2)
  })

  it('重新进入检测到暂存并提示；恢复后回填内容', async () => {
    putDraft()
    mockApi(draftMocks)
    const { w } = await mountApp('/contracts/new')
    await settle()
    expect(w.text()).toContain('检测到上次未保存的填写')
    const restoreBtn = w.findAll('button').find((b) => b.text() === '恢复填写')!
    await restoreBtn.trigger('click'); await settle()
    expect(w.text()).not.toContain('检测到上次未保存的填写')
    await w.findAll('.steps .st')[4].trigger('click'); await settle()
    const calcInput = w.findAll('label').find((l) => l.text() === '计算面积（㎡）')!.element.parentElement!.querySelector('input') as HTMLInputElement
    expect(calcInput.value).toBe('88.88')  // 旧暂存未预填时按合同面积回填
    await w.findAll('.steps .st')[5].trigger('click'); await settle()
    expect(w.text()).toContain('88.88')
  })

  it('放弃暂存后清除，提示条消失', async () => {
    putDraft()
    mockApi(draftMocks)
    const { w } = await mountApp('/contracts/new')
    await settle()
    const discardBtn = w.findAll('button').find((b) => b.text() === '放弃')!
    await discardBtn.trigger('click'); await settle()
    expect(sessionStorage.getItem(KEY)).toBeNull()
    expect(w.text()).not.toContain('检测到上次未保存的填写')
  })
})

describe('出租矩阵汇总', () => {
  it('总面积与在租面积均取房源计租面积，同时显示间数与面积出租率', async () => {
    mockApi({ ...common, 'GET /units': () => [
      { unit_id: 'A-101', block: 'A', floor_num: 1, room: '101', rent_area: 100, unit_status: '在租' },
      { unit_id: 'A-102', block: 'A', floor_num: 1, room: '102', rent_area: 50, unit_status: '退租中' },
      { unit_id: 'B-101', block: 'B', floor_num: 1, room: '101', rent_area: 300, unit_status: '空置' },
    ] })
    const { w } = await mountApp('/matrix')
    expect(w.find('.pagehead .sub').text()).toBe(
      '3 间（已租 2 间）· 450㎡（在租面积 150 ㎡）· 间数出租率 66.7% · 面积出租率 33.3%')
  })
})

void flushPromises; void vi
