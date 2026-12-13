// 基础数据（合作主体 / 收款账号 / 税率）与合同明细绑定、应收台账联动
import { beforeEach, describe, expect, it } from 'vitest'
import DialogHost from '../components/DialogHost.vue'
import { mount } from '@vue/test-utils'
import { dialog } from '../stores/dialog'
import { ME, mockApi, mountApp, settle } from './helpers'

beforeEach(() => { document.body.innerHTML = ''; sessionStorage.clear() })

const MASTER = {
  'GET /entities': () => ({ items: [
    { id: 1, credit_code: '91310000MA1K90001X', legal_entity: '甲方置业', tax_point: 6, is_valid: true },
    { id: 2, credit_code: '91310000MA1K90002X', legal_entity: '旧主体', tax_point: 0, is_valid: false },
  ] }),
  'GET /bank-accounts': () => ({ items: [
    { id: 1, account_id: 'BA0001', entity_id: 1, entity_name: '甲方置业', bank: '工商银行', account_name: '甲方置业',
      account_tail: '0123', account_no: '**** **** 0123', is_default: true, is_valid: true },
  ] }),
  'GET /tax-rates': () => ({ items: [
    { id: 1, code: 'T6', label: '增值税 6%', rate: 6, description: '一般计税', is_valid: true, sort_order: 1 },
    { id: 2, code: 'T0', label: '免税', rate: 0, description: '', is_valid: false, sort_order: 2 },
  ] }),
  'GET /pay-terms': () => ({ items: [
    { id: 1, code: '押一付一', deposit_months: 1, cycle_months: 1, description: '月付', is_active: true, sort_order: 1 },
    { id: 2, code: '押三付三', deposit_months: 3, cycle_months: 3, description: '季付', is_active: true, sort_order: 2 },
  ] }),
}
const adminPerms = ['contract.view:full', 'receivable.manage:full', 'admin.manage:full', 'user.view:full', 'reminder.rule_manage:full', 'master.manage:full']

describe('基础数据维护页', () => {
  it('四页签列出主体 / 脱敏账号 / 税率 / 付款方式；不再有数据字典', async () => {
    const calls = mockApi({ ...MASTER,
      'GET /auth/me': () => ME(adminPerms), 'GET /reminders': () => ({ items: [], unread: 0 }),
      'POST /pay-terms': () => ({ id: 3 }), 'PUT /pay-terms': () => ({}) })
    const { w } = await mountApp('/master-data')
    expect(w.find('h1').text()).toBe('基础数据')
    expect(w.findAll('.tabs .t').map((t) => t.text())).toEqual(['合作主体', '收款账号', '税率字典', '付款方式'])
    expect(calls.some((c) => c.path.startsWith('/dict-'))).toBe(false)
    expect(w.text()).toContain('甲方置业')
    expect(w.text()).not.toContain('6222021234567890')

    // 主体 / 账号 / 税率 / 付款方式：停用不删除
    const baseCards = w.findAll('.card.t').slice(0, 4)
    expect(baseCards.some((c) => c.findAll('.lnk').some((l) => l.text() === '删除'))).toBe(false)
    await baseCards[0].findAll('table.tb tbody tr')[0].findAll('.lnk').find((l) => l.text() === '停用')!.trigger('click'); await settle()
    dialog.confirm!.resolve(true); await settle()
    expect(calls.find((c) => c.method === 'PUT' && c.path === '/entities/1')!.body).toMatchObject({ is_valid: false })

    // 账号页签：脱敏展示
    await w.findAll('.tabs .t')[1].trigger('click'); await settle()
    expect(w.text()).toContain('**** **** 0123')
    expect(w.text()).not.toContain('6222021234567890')

    // 税率页签
    await w.findAll('.tabs .t')[2].trigger('click'); await settle()
    expect(w.text()).toContain('增值税 6%')

    // 付款方式页签：增改停用，不提供删除；押付配置直接用于押金计算
    await w.findAll('.tabs .t')[3].trigger('click'); await settle()
    expect(w.text()).toContain('押 1 付 1')
    expect(w.text()).toContain('押 3 付 3')
    const payCard = w.findAll('.card.t')[3]
    expect(payCard.findAll('.lnk').some((l) => l.text() === '删除')).toBe(false)
    await payCard.find('button').trigger('click'); await settle()
    await dialog.form!.spec.onSubmit!({ code: '押二付二', deposit_months: '2', cycle_months: '2',
      description: '两月付', sort_order: '3', is_active: 'true', reason: '新增' })
    dialog.form!.resolve({}); await settle()
    expect(calls.find((c) => c.method === 'POST' && c.path === '/pay-terms')!.body)
      .toMatchObject({ code: '押二付二', deposit_months: 2, cycle_months: 2, is_active: true })
    await w.findAll('.card.t')[3].findAll('.lnk').find((l) => l.text() === '停用')!.trigger('click'); await settle()
    dialog.confirm!.resolve(true); await settle()
    expect(calls.find((c) => c.method === 'PUT' && c.path === '/pay-terms')!.body)
      .toMatchObject({ id: 1, is_active: false })

    mount(DialogHost, { attachTo: document.body }); await settle()
  })

  it('master.manage 只读角色可查看四页签，但不出现新增 / 编辑 / 停用入口', async () => {
    const calls = mockApi({ ...MASTER,
      'GET /auth/me': () => ME(['contract.view:full', 'master.manage:read']),
      'GET /reminders': () => ({ items: [], unread: 0 }) })
    const { w } = await mountApp('/master-data')
    expect(w.find('h1').text()).toBe('基础数据')
    expect(w.text()).toContain('甲方置业')
    expect(w.findAll('.card.t button').some((b) => b.text().includes('新增'))).toBe(false)
    expect(w.findAll('.card.t .lnk').some((l) => ['编辑', '停用', '启用'].includes(l.text()))).toBe(false)
    expect(calls.some((c) => c.method !== 'GET')).toBe(false)
  })
})

describe('合同明细绑定基础数据', () => {
  const contract = { contract_no: 'C-1', tenant: '甲', tenant_id: 'T-1', unit_summary: '3|A|1203', area: 168,
    monthly_rent: 12775, rent_start: '2026-05-01', end_date: '2029-04-30', lc: 'leasing', pay_terms: '押三付三',
    entity_id: 1, entity_name: '甲方置业', entity_credit_code: '91310000MA1K90001X', entity_default_tax_point: 6,
    account_id: 1, account_no: '**** **** 0123', account_tail: '0123', account_bank: '工商银行',
    tax_rate_id: 1, tax_rate_label: '增值税 6%', tax_point: 0.06, amount_basis: '不含税' }
  const base = (perms: string[]) => ({
    ...MASTER,
    'GET /auth/me': () => ME(perms),
    'GET /reminders': () => ({ items: [], unread: 0 }),
    'GET /contracts/C-1': () => contract,
    'GET /contracts/C-1/units': () => ({ items: [] }),
    'GET /contracts/C-1/payment-plan': () => ({ items: [], total: 0 }),
  })

  it('展示合作主体 / 账号 / 税率，并可发起维护写入审计', async () => {
    const calls = mockApi({ ...base(adminPerms), 'PATCH /contracts/C-1/billing': () => contract })
    const { w } = await mountApp('/contracts/C-1')
    expect(w.text()).toContain('甲方置业')
    expect(w.text()).toContain('增值税 6%')
    expect(w.text()).toContain('**** **** 0123')
    expect(w.findAll('.btn').some((b) => b.text() === '维护结算信息')).toBe(true)

    await w.findAll('.btn').find((b) => b.text() === '维护结算信息')!.trigger('click'); await settle()
    expect(dialog.form!.spec.title).toContain('维护结算信息')
    await dialog.form!.spec.onSubmit!({ entity_id: '1', account_id: '1', tax_rate_id: '2', need_invoice: '是', reason: '调整税率' })
    expect(calls.find((c) => c.method === 'PATCH' && c.path === '/contracts/C-1/billing')!.body)
      .toMatchObject({ entity_id: 1, account_id: 1, tax_rate_id: 2, need_invoice: true, reason: '调整税率' })
    dialog.form!.resolve({}); await settle()
  })

  it('无 receivable.manage 权限：没有维护结算信息入口', async () => {
    mockApi(base(['contract.view:full']))
    const { w } = await mountApp('/contracts/C-1')
    expect(w.findAll('.btn').some((b) => b.text() === '维护结算信息')).toBe(false)
  })

  it('生成收款计划：提供两种免租期处理方式并提交 free_mode', async () => {
    const calls = mockApi({ ...base([...adminPerms, 'plan.edit_unreconciled:full']),
      'POST /contracts/C-1/payment-plan': () => ({ items: [], total: 0 }) })
    const { w } = await mountApp('/contracts/C-1')
    await w.findAll('.btn').find((b) => b.text() === '生成收款计划')!.trigger('click'); await settle()
    const spec = dialog.form!.spec
    const mode = spec.fields.find((f) => f.key === 'free_mode')!
    expect(mode.options!.map((o) => o.value)).toEqual(['zero', 'spread'])
    expect(mode.options!.map((o) => o.label)).toContain('免租期金额为 0')
    dialog.form!.resolve({ start_date: '2025-02-25', cycle_months: '3', free_mode: 'spread' })
    await settle()
    expect(calls.find((c) => c.method === 'POST' && c.path === '/contracts/C-1/payment-plan')!.body)
      .toMatchObject({ start_date: '2025-02-25', cycle_months: 3, free_mode: 'spread' })
  })
})

describe('应收台账主体 / 账号筛选与列', () => {
  const bill = (no: string, entity_name: string, account_id: string, tax_point: number) => ({
    bill_no: no, contract_id: 'C-1', tenant: '甲', cat: '房租', due_date: '2026-08-05', period_from: '2026-08-01', period_to: '2026-08-31',
    amount: 100, received: 0, outstanding: 100, bill_status: 'pending', overdue_days: 1, tax_point,
    entity_name, account_id,
  })
  it('显示三列并按主体 / 账号筛选，KPI 摘要联动', async () => {
    mockApi({
      'GET /auth/me': () => ME(adminPerms), 'GET /reminders': () => ({ items: [], unread: 0 }),
      'GET /receivables': () => ({ items: [bill('A', '甲方置业', '**** **** 0123', 0.06), bill('B', '乙方地产', '**** **** 9999', 0)], total: 2 }),
    })
    const { w } = await mountApp('/ledger')
    const head = w.findAll('thead th').map((t) => t.text())
    expect(head).toContain('合作主体')
    expect(head).toContain('收款账号')
    expect(head).toContain('税率（开票信息）')
    expect(head).toContain('应收（不含税）')
    expect(head).toContain('已收（不含税）')
    expect(head).toContain('未收（不含税）')
    const sels = w.findAll('.filters select')
    expect(sels.length).toBe(6)
    await sels[4].setValue('甲方置业'); await settle()
    expect(w.text()).toContain('筛选：甲方置业')
    const billRows = w.findAll('.card.t table.tb')[0].findAll('tbody tr')
    expect(billRows.length).toBe(1)
    expect(billRows[0].text()).toContain('甲方置业')
    expect(w.findAll('.kpi .lf')[0].text()).toContain('甲方置业')
  })
})
