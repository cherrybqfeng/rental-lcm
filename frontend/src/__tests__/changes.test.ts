// 变更单与收款计划逐期编辑
import { describe, it, expect, beforeEach } from 'vitest'
import { afterPayload, baLines, typeFields, CHANGE_STATUS } from '../lib/changes'
import { dialog } from '../stores/dialog'
import { ME, mockApi, mountApp, settle } from './helpers'

beforeEach(() => { document.body.innerHTML = ''; sessionStorage.clear() })

describe('变更单纯函数', () => {
  it('前后对照文案：金额 / 日单价 / 百分比 / 日期 / 空值', () => {
    expect(baLines({ monthly_rent: { before: 12775, after: 9000 }, price_day: { before: 2.5, after: 1.7613 }, escalation_rate: { before: 0.05, after: 0.03 } }))
      .toEqual(['月租金：¥12,775.00 → ¥9,000.00', '日单价：¥2.5000 → ¥1.7613', '递增率：5% → 3%'])
    expect(baLines({ end_date: { before: '2029-04-30', after: '2030-04-30' }, remark: { before: '', after: '改作办公' } })).toEqual(['到期日：2029-04-30 → 2030-04-30', '备注：— → 改作办公'])
    expect(baLines(null)).toEqual([])
  })
  it('各类型表单字段与提交载荷（数值转数字、空值不传）', () => {
    const c = { monthly_rent: 12775, end_date: '2029-04-30', pay_terms: '押三付三', remark: '' }
    expect(typeFields('租金', c).map((f) => f.key)).toEqual(['monthly_rent', 'escalation_rate'])
    expect(typeFields('租期', c)[0]).toMatchObject({ key: 'end_date', type: 'date', required: true })
    expect(typeFields('付款', c)[0].value).toBe('押三付三')
    expect(typeFields('用途', c)[0].type).toBe('textarea')
    expect(afterPayload('租金', { monthly_rent: '9000', escalation_rate: '' })).toEqual({ monthly_rent: 9000 })
    expect(afterPayload('租金', { monthly_rent: '9000', escalation_rate: '0.03' })).toEqual({ monthly_rent: 9000, escalation_rate: 0.03 })
    expect(afterPayload('付款', { pay_terms: ' 押三付一 ' })).toEqual({ pay_terms: '押三付一' })
    expect(typeFields('面积', { area: 168 })[0]).toMatchObject({ key: 'area', type: 'number', value: '168' })
    const opts = [{ value: 'T-1', label: '甲' }, { value: 'T-2', label: '乙' }]
    expect(typeFields('主体', { tenant_id: 'T-1' }, opts)[0].options).toEqual([{ value: 'T-2', label: '乙' }])
    expect(afterPayload('面积', { area: '90.5' })).toEqual({ area: 90.5 })
    expect(afterPayload('主体', { tenant_id: 'T-2' })).toEqual({ tenant_id: 'T-2' })
    expect(baLines({ area: { before: 168, after: 90 }, tenant: { before: '甲', after: '乙' }, tenant_id: { before: 'T-1', after: 'T-2' } })).toEqual(['面积：168 ㎡ → 90 ㎡', '承租人：甲 → 乙'])
    expect(CHANGE_STATUS.draft[0]).toBe('待审批')
  })
})

describe('合同详情 · 变更与计划编辑', () => {
  const contract = { contract_no: 'C-1', tenant: '甲', tenant_id: 'T-1', agent_id: 'A-2026-01', agent_name: 'XX代理', unit_summary: '3|A|1203', area: 168, monthly_rent: 12775, rent_start: '2026-05-01', end_date: '2029-04-30', lc: 'leasing', pay_terms: '押三付三' }
  const bill = (no: string, o: any = {}) => ({ bill_no: no, cat: '房租', period_from: '2026-05-01', period_to: '2026-07-31', due_date: '2026-05-05', amount: 100, received: 0, outstanding: 100, bill_status: 'pending', overdue_days: 0, grace_days: 0, tax_point: 0, ...o })
  const change = (o: any = {}) => ({ no: 'CH-1', type: '租金', status: 'draft', before_after: { monthly_rent: { before: 12775, after: 9000 } }, effective_at: '2026-08-01', doc_ref: 'XY-1', note: '调价', created_by: '申请人', approved_by: '', ...o })
  const base = (perms: string[], changes: any[] = [change()]) => ({
    'GET /auth/me': () => ME(perms),
    'GET /reminders': () => ({ items: [], unread: 0 }),
    'GET /contracts/C-1': () => contract, 'GET /contracts/C-1/units': () => ({ items: [] }),
    'GET /contracts/C-1/payment-plan': () => ({ items: [bill('B1'), bill('B2', { received: 50, outstanding: 50, bill_status: 'partial' })], total: 200 }),
    'GET /contracts/C-1/changes': () => ({ items: changes }),
  })
  const tab = (w: any, name: string) => w.findAll('.tabs .t').find((t: any) => t.text() === name)!.trigger('click')

  it('关联与快照：展示适用税率 / 是否开票，不重复展示税率与账号快照', async () => {
    mockApi(base(['contract.view:full']))
    const { w } = await mountApp('/contracts/C-1')
    const card = w.findAll('.card').find((c: any) => c.text().includes('关联与快照'))!
    expect(card.text()).toContain('关联与快照')
    expect(card.text()).toContain('适用税率')
    expect(card.text()).toContain('收款账号')
    expect(card.text()).toContain('金额口径')
    expect(card.text()).toContain('不含税')
    expect(card.text()).toContain('是否开票')
    expect(card.text()).not.toContain('含税价')
    expect(card.text()).not.toContain('税率快照')
    expect(card.text()).not.toContain('收款账号快照')
    const agentValue = card.findAll('.dt').find((d: any) => d.text() === '成交渠道')!.element.nextElementSibling as HTMLElement
    expect(agentValue.textContent).toContain('XX代理')
    expect(agentValue.textContent).toContain('A-2026-01')
    const agentNo = agentValue.querySelector('span') as HTMLElement
    expect(agentNo.className).toContain('mono')
    expect(agentNo.style.color).not.toBe('')
    expect(agentNo.style.fontSize).toBe('11px')
  })

  it('审批人：看到前后对照与批准 / 驳回；批准需确认并调用审批接口，生效摘要提示', async () => {
    const calls = mockApi({ ...base(['contract.view:full', 'approval.execute:full']), 'POST /approvals': () => ({ no: 'CH-1', status: 'effective', summary: { repriced: 11, added: 0, voided: 0 } }) })
    const { w } = await mountApp('/contracts/C-1')
    await tab(w, '变更记录'); await settle()
    expect(w.text()).toContain('月租金：¥12,775.00 → ¥9,000.00')
    expect(w.text()).toContain('待审批')
    expect(w.findAll('.lnk').some((l) => l.text() === '补充')).toBe(false) // 无 contract.create：不能补充
    await w.findAll('.lnk').find((l) => l.text() === '批准')!.trigger('click'); await settle()
    expect(dialog.confirm!.message).toContain('确认批准变更单 CH-1')
    dialog.confirm!.resolve(true); await settle()
    expect(calls.find((c) => c.path === '/approvals')!.body).toEqual({ ref_type: 'change', ref_id: 'CH-1', action: 'approve' })
    expect(dialog.toast).toBe('已生效：重算 11 期、新增 0 期、作废 0 期')
  })

  it('审批被服务端拒绝（缺补充协议编号 / 自批）：提示原因，不假装成功', async () => {
    mockApi({ ...base(['contract.view:full', 'approval.execute:full'], [change({ doc_ref: '' })]),
      'POST /approvals': () => new Response(JSON.stringify({ code: 'CONFLICT', message: '缺补充协议编号，变更不得生效' }), { status: 409 }) })
    const { w } = await mountApp('/contracts/C-1')
    await tab(w, '变更记录'); await settle()
    await w.findAll('.lnk').find((l) => l.text() === '批准')!.trigger('click'); await settle()
    dialog.confirm!.resolve(true); await settle()
    expect(dialog.toast).toBe('缺补充协议编号，变更不得生效')
  })

  it('申请人：两步新建（先选类型再填字段）；缺生效日被拦；提交带 after / 生效日 / 补充协议编号', async () => {
    const calls = mockApi({ ...base(['contract.view:full', 'contract.create:full'], []), 'POST /contracts/C-1/changes': () => change() })
    const { w } = await mountApp('/contracts/C-1')
    await tab(w, '变更记录'); await settle()
    expect(w.findAll('.lnk').some((l) => l.text() === '批准')).toBe(false) // 无审批权
    await w.findAll('.btn-s').find((b) => b.text().includes('新建变更单'))!.trigger('click'); await settle()
    expect(dialog.form!.spec.fields[0].options!.map((o) => o.value)).toEqual(['租金', '租期', '付款', '用途', '面积', '主体'])
    dialog.form!.resolve({ type: '租金' }); await settle()
    await new Promise((r) => setTimeout(r, 0)); await settle()
    const spec = dialog.form!.spec
    expect(spec.title).toBe('租金变更')
    expect(spec.fields.find((f) => f.key === 'effective_at')).toMatchObject({ required: true })
    const err = await spec.onSubmit!({ monthly_rent: '9000', escalation_rate: '', effective_at: '2026-08-01', doc_ref: 'XY-1', note: '调价' })
    expect(err).toBeUndefined()
    expect(calls.find((c) => c.method === 'POST' && c.path === '/contracts/C-1/changes')!.body)
      .toEqual({ type: '租金', after: { monthly_rent: 9000 }, effective_at: '2026-08-01', doc_ref: 'XY-1', note: '调价' })
  })

  it('主体变更：第二步的承租人下拉来自客户列表，排除现承租人与黑名单；提交带 tenant_id', async () => {
    const calls = mockApi({ ...base(['contract.view:full', 'contract.create:full'], []),
      'GET /tenants': () => ({ items: [{ tenant_id: 'T-1', name: '甲' }, { tenant_id: 'T-2', name: '乙' }, { tenant_id: 'T-3', name: '黑', blacklist_flag: true }] }),
      'POST /contracts/C-1/changes': () => change({ type: '主体' }) })
    const { w } = await mountApp('/contracts/C-1')
    await tab(w, '变更记录'); await settle()
    await w.findAll('.btn-s').find((b) => b.text().includes('新建变更单'))!.trigger('click'); await settle()
    dialog.form!.resolve({ type: '主体' }); await settle()
    await new Promise((r) => setTimeout(r, 0)); await settle()
    const f = dialog.form!.spec.fields.find((x) => x.key === 'tenant_id')!
    expect(f.options!.map((o) => o.value)).toEqual(['T-2'])
    await dialog.form!.spec.onSubmit!({ tenant_id: 'T-2', effective_at: '', doc_ref: 'XY-9', note: '' })
    expect(calls.find((c) => c.method === 'POST' && c.path === '/contracts/C-1/changes')!.body)
      .toEqual({ type: '主体', after: { tenant_id: 'T-2' }, effective_at: undefined, doc_ref: 'XY-9', note: '' })
  })

  it('收款计划：每行区分全额 / 部分核销入口，弹窗按入口预置模式', async () => {
    mockApi(base(['contract.view:full', 'receivable.manage:full'], []))
    const { w } = await mountApp('/contracts/C-1')
    await tab(w, '收款计划'); await settle()
    const links = w.findAll('tbody .op .lnk').map((l) => l.text())
    expect(links).toEqual(['全额核销', '部分核销', '全额核销', '部分核销'])
    await w.findAll('tbody .op .lnk').find((l) => l.text() === '全额核销')!.trigger('click'); await settle()
    let modeBtns = w.findAll('.modal .btn-s').filter((b) => b.text() === '全额核销' || b.text() === '部分核销')
    expect(modeBtns.find((b) => b.text() === '全额核销')!.classes()).toContain('btn-p')
    await w.findAll('.modal .btn-o').find((b) => b.text() === '取消')!.trigger('click'); await settle()
    await w.findAll('tbody .op .lnk').find((l) => l.text() === '部分核销')!.trigger('click'); await settle()
    modeBtns = w.findAll('.modal .btn-s').filter((b) => b.text() === '全额核销' || b.text() === '部分核销')
    expect(modeBtns.find((b) => b.text() === '部分核销')!.classes()).toContain('btn-p')
  })

  it('收款计划：仅未核销期次有「编辑」；表单要求原因；保存调用逐期编辑接口并提示合计变化', async () => {
    const calls = mockApi({ ...base(['contract.view:full', 'plan.edit_unreconciled:full']),
      'PATCH /receivables/B1/edit': () => ({ amount: 80, plan_total: 180, plan_total_before: 200 }) })
    const { w } = await mountApp('/contracts/C-1')
    await tab(w, '收款计划'); await settle()
    const edits = w.findAll('.lnk').filter((l) => l.text() === '编辑')
    expect(edits.length).toBe(1) // 第 2 期已有核销，锁定
    await edits[0].trigger('click'); await settle()
    expect(dialog.form!.spec.fields.map((f) => f.key)).toEqual(['scope', 'amount', 'due_date', 'grace_days', 'cat', 'reason'])
    expect(dialog.form!.spec.fields[5].required).toBe(true)
    const v = { scope: 'this', amount: '80', due_date: '2026-05-10', grace_days: '2', cat: '物业费', reason: '协商减免' }
    await dialog.form!.spec.onSubmit!(v)
    expect(calls.find((c) => c.method === 'PATCH')!.body).toEqual({ scope: 'this', amount: 80, due_date: '2026-05-10', grace_days: 2, cat: '物业费', reason: '协商减免' })
    dialog.form!.resolve(v); await settle()
    expect(dialog.toast).toBe('已保存；计划合计 ¥200.00 → ¥180.00')
  })

  it('收款计划：选「该帐期及后续」时提示级联更新期数', async () => {
    const calls = mockApi({ ...base(['contract.view:full', 'plan.edit_unreconciled:full']),
      'PATCH /receivables/B1/edit': () => ({ amount: 80, scope: 'subsequent', cascade_count: 3, cascade_errors: [] }) })
    const { w } = await mountApp('/contracts/C-1')
    await tab(w, '收款计划'); await settle()
    const edits = w.findAll('.lnk').filter((l) => l.text() === '编辑')
    await edits[0].trigger('click'); await settle()
    const v = { scope: 'subsequent', amount: '80', due_date: '2026-05-10', grace_days: '2', cat: '房租', reason: '统一调价' }
    await dialog.form!.spec.onSubmit!(v)
    expect(calls.find((c) => c.method === 'PATCH')!.body).toEqual({ scope: 'subsequent', amount: 80, due_date: '2026-05-10', grace_days: 2, cat: '房租', reason: '统一调价' })
    dialog.form!.resolve(v); await settle()
    expect(dialog.toast).toBe('已保存；级联更新了 3 期')
  })

  it('无 plan.edit_unreconciled 权限：没有计划编辑入口', async () => {
    mockApi(base(['contract.view:full', 'receivable.manage:full']))
    const { w } = await mountApp('/contracts/C-1')
    await tab(w, '收款计划'); await settle()
    expect(w.findAll('.lnk').some((l) => l.text() === '编辑')).toBe(false)
    expect(w.findAll('button').some((b) => b.text() === '＋ 添加科目账单')).toBe(false)
  })

  it('收款计划：表格正确显示科目列；可新增科目账单', async () => {
    const calls = mockApi({ ...base(['contract.view:full', 'plan.edit_unreconciled:full']),
      'GET /contracts/C-1/payment-plan': () => ({ items: [bill('B1'), bill('B1-T', { cat: '税金', amount: 6 }), bill('B2', { cat: '物业费' })], total: 206 }),
      'POST /contracts/C-1/bills': () => ({ bill_no: 'BL-202610-M00101', cat: '水电费', amount: 250, due_date: '2026-10-05' }) })
    const { w } = await mountApp('/contracts/C-1')
    await tab(w, '收款计划'); await settle()
    const rows = w.findAll('.tabpane table.tb tbody tr')
    expect(rows[0].findAll('td')[1].text()).toBe('房租')
    expect(rows[1].findAll('td')[1].text()).toBe('税金')
    expect(rows[2].findAll('td')[1].text()).toBe('物业费')

    await w.findAll('button').find((b) => b.text() === '＋ 添加科目账单')!.trigger('click'); await settle()
    expect(dialog.form!.spec.title).toContain('添加科目账单')
    expect(dialog.form!.spec.fields.map((f) => f.key)).toEqual(['cat', 'amount', 'due_date', 'grace_days', 'reason'])
    const v = { cat: '水电费', amount: '250', due_date: '2026-10-05', grace_days: '0', reason: '代收水电' }
    await dialog.form!.spec.onSubmit!(v)
    expect(calls.find((c) => c.method === 'POST' && c.path === '/contracts/C-1/bills')!.body)
      .toEqual({ cat: '水电费', amount: 250, due_date: '2026-10-05', grace_days: 0, reason: '代收水电' })
    dialog.form!.resolve(v); await settle()
    expect(dialog.toast).toBe('科目账单已添加')
  })
})

describe('合同详情 · 收款记录红冲', () => {
  const contract = { contract_no: 'C-1', tenant: '甲', tenant_id: 'T-1', unit_summary: '3|A|1203', area: 168, monthly_rent: 12775, rent_start: '2026-05-01', end_date: '2029-04-30', lc: 'leasing', pay_terms: '押三付三' }
  const rc = (id: number, o: any = {}) => ({ id, bill_no: 'B1', period_from: '2026-05-01', period_to: '2026-07-31', cat: '房租', amount: 100, paid_date: '2026-05-05', voucher_no: '', remark: '', reason: '', operator: '财务', is_reversal: false, reversed: false, ...o })
  const base = (perms: string[]) => ({
    'GET /auth/me': () => ME(perms), 'GET /reminders': () => ({ items: [], unread: 0 }),
    'GET /contracts/C-1': () => contract, 'GET /contracts/C-1/units': () => ({ items: [] }),
    'GET /contracts/C-1/payment-plan': () => ({ items: [], total: 0 }), 'GET /contracts/C-1/changes': () => ({ items: [] }),
    'GET /contracts/C-1/receipts': () => ({ items: [rc(1), rc(2, { reversed: true }), rc(3, { amount: -100, is_reversal: true, remark: '红冲 #2', reason: '录错' })], total: 100 }),
  })
  const tab = (w: any, name: string) => w.findAll('.tabs .t').find((t: any) => t.text() === name)!.trigger('click')

  it('仅未冲销的原始收款有「红冲」；需原因；提交调用红冲接口', async () => {
    const calls = mockApi({ ...base(['contract.view:full', 'receivable.manage:full']), 'POST /receipts/1/reverse': () => ({ id: 4 }) })
    const { w } = await mountApp('/contracts/C-1')
    await tab(w, '收款记录'); await settle()
    expect(w.findAll('.lnk').filter((l) => l.text() === '红冲').length).toBe(1)
    expect(w.text()).toContain('已红冲')
    await w.findAll('.lnk').find((l) => l.text() === '红冲')!.trigger('click'); await settle()
    expect(dialog.form!.spec.fields[0]).toMatchObject({ key: 'reason', required: true })
    await dialog.form!.spec.onSubmit!({ reason: '录错账单' })
    expect(calls.find((c) => c.path === '/receipts/1/reverse')!.body).toEqual({ reason: '录错账单' })
  })
  it('无收款权限：没有红冲入口', async () => {
    mockApi(base(['contract.view:full']))
    const { w } = await mountApp('/contracts/C-1')
    await tab(w, '收款记录'); await settle()
    expect(w.findAll('.lnk').some((l) => l.text() === '红冲')).toBe(false)
  })
})
