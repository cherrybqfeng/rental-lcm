// 应付台账：佣金计提后进入台账，并在台账完成核销
import { beforeEach, describe, expect, it } from 'vitest'
import { dialog } from '../stores/dialog'
import { ME, mockApi, mountApp, settle } from './helpers'

beforeEach(() => { document.body.innerHTML = ''; sessionStorage.clear() })

const AGENT = { agent_id: 'A-1', agent: '德诚代理' }
const ROWS = [
  { settle_no: 'CS-1', contract_id: 'HT-1', tenant: '客户甲', agent_id: 'A-1', fee_type: '中介费',
    accrual_date: '2026-12-01', amount: 300, paid: 0, outstanding: 300, status: '待结算', payable_status: '待核销' },
  { settle_no: 'CS-2', contract_id: 'HT-2', tenant: '客户乙', agent_id: 'A-1', fee_type: '招商服务费',
    accrual_date: '2026-11-02', amount: 200, paid: 50, outstanding: 150, status: '部分', payable_status: '部分核销' },
]
const common = {
  'GET /auth/me': () => ME(),
  'GET /reminders': () => ({ items: [], unread: 0 }),
  'GET /agents': () => [AGENT],
  'GET /payables?page_size=200': () => ({ items: ROWS, total: ROWS.length,
    totals: { payable: 500, paid: 50, outstanding: 450 } }),
}

describe('应付台账', () => {
  it('导航可见；每行全额/部分两个核销入口，弹层按模式锁定金额并提交 mode', async () => {
    const calls = mockApi({ ...common,
      'POST /payables/CS-1/write-off': (c) => ({
        ...ROWS[0], paid: c.body.amount, outstanding: 300 - c.body.amount,
        payable_status: c.body.mode === 'full' ? '已核销' : '部分核销',
      }),
    })
    const { w } = await mountApp('/payables')
    expect(w.find('h1').text()).toBe('应付台账')
    expect(w.text()).toContain('¥500')
    expect(w.text()).toContain('¥50')
    expect(w.text()).toContain('¥450')
    expect(w.text()).toContain('CS-1')
    expect(w.text()).toContain('德诚代理')
    expect(w.text()).toContain('待核销 / 部分核销 / 已核销')
    expect(w.findAll('tbody .lnk').map((x) => x.text())).toEqual(['全额核销', '部分核销', '全额核销', '部分核销'])

    // 全额核销：金额锁定为未核销余额，不可修改
    await w.findAll('tbody .lnk').find((x) => x.text() === '全额核销')!.trigger('click'); await settle()
    let spec = dialog.form!.spec
    expect(spec.title).toContain('全额核销')
    expect(spec.fields.map((f) => f.key)).toEqual(['amount', 'paid_date', 'voucher', 'remark'])
    expect(spec.fields[0].value).toBe('300.00')
    expect(spec.fields[0].disabled).toBe(true)
    let v = { amount: '300', paid_date: '2026-12-13', voucher: 'PAY-9', remark: '结清' }
    expect(await spec.onSubmit!(v)).toBeUndefined()
    expect(calls.find((c) => c.path === '/payables/CS-1/write-off')!.body)
      .toEqual({ amount: 300, mode: 'full', paid_date: '2026-12-13', voucher: 'PAY-9', remark: '结清' })
    dialog.form!.resolve(v); await settle()
    expect(dialog.toast).toBe('已全额核销')

    // 部分核销：金额可填，带 mode=partial
    await w.findAll('tbody .lnk').find((x) => x.text() === '部分核销')!.trigger('click'); await settle()
    spec = dialog.form!.spec
    expect(spec.title).toContain('部分核销')
    expect(spec.fields[0].disabled).not.toBe(true)
    expect(spec.fields[0].value).toBe('')
    v = { amount: '100', paid_date: '2026-12-13', voucher: 'PAY-10', remark: '首付' }
    expect(await spec.onSubmit!(v)).toBeUndefined()
    const calls2 = calls.filter((c) => c.path === '/payables/CS-1/write-off')
    expect(calls2[calls2.length - 1].body)
      .toEqual({ amount: 100, mode: 'partial', paid_date: '2026-12-13', voucher: 'PAY-10', remark: '首付' })
    dialog.form!.resolve(v); await settle()
    expect(dialog.toast).toBe('已部分核销')
  })

  it('佣金页计提确认后跳转到应付台账，并按全额 / 部分核销入口带模式', async () => {
    const calls = mockApi({ ...common,
      'GET /commissions?page_size=200': () => ({ items: [
        { settle_no: 'CS-1', contract_id: 'HT-1', agent_id: 'A-1', fee_type: '中介费', amount: 300,
          paid: 0, outstanding: 300, status: '待结算' },
      ], total: 1 }),
      'GET /contracts?page_size=200': () => ({ items: [], total: 0 }),
    })
    const { w, router } = await mountApp('/commissions')
    expect(w.text()).toContain('确认后到【应付台账】全额 / 部分核销')
    const links = w.findAll('tbody .lnk')
    expect(links.map((x) => x.text())).toEqual(['全额核销', '部分核销'])
    await links[1].trigger('click'); await settle()
    expect(router.currentRoute.value.path).toBe('/payables')
    expect(router.currentRoute.value.query.q).toBe('CS-1')
    expect(router.currentRoute.value.query.mode).toBe('partial')
    await router.push('/commissions'); await settle()
    await w.findAll('tbody .lnk').find((x) => x.text() === '全额核销')!.trigger('click'); await settle()
    expect(router.currentRoute.value.query.mode).toBe('full')
    expect(calls.some((c) => c.path.includes('/settle'))).toBe(false)
  })

  it('带 mode 从佣金页跳来时，应付台账直接打开对应模式的核销弹层', async () => {
    mockApi(common)
    const { w } = await mountApp('/payables?q=CS-1&mode=partial')
    await settle()
    expect(w.find('h1').text()).toBe('应付台账')
    expect(dialog.form!.spec.title).toContain('部分核销 CS-1')
    expect(dialog.form!.spec.fields[0].disabled).not.toBe(true)
  })
})
