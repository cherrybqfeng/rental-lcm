// 应付台账：佣金计提后进入台账，并在台账完成核销
import { beforeEach, describe, expect, it } from 'vitest'
import { dialog } from '../stores/dialog'
import { ME, mockApi, mountApp, settle } from './helpers'

beforeEach(() => { document.body.innerHTML = ''; sessionStorage.clear() })

const AGENT = { agent_id: 'A-1', agent: '德诚代理' }
const ROWS = [
  { settle_no: 'CS-1', payable_no: 'PY-202612-0001', contract_id: 'HT-1', tenant: '客户甲', agent_id: 'A-1', fee_type: '中介费', type: '佣金计提',
    accrual_date: '2026-12-01', amount: 300, paid: 0, outstanding: 300, status: '待结算', payable_status: '待核销' },
  { settle_no: 'CS-2', payable_no: 'PY-202611-0001', contract_id: 'HT-2', tenant: '客户乙', agent_id: 'A-1', fee_type: '招商服务费', type: '佣金计提',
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
  it('导航可见；每行单一核销入口，弹层预填未核销余额，全额/部分均可，强校验不超过余额', async () => {
    const calls = mockApi({ ...common,
      'POST /payables/CS-1/write-off': (c) => ({
        ...ROWS[0], paid: c.body.amount, outstanding: 300 - c.body.amount,
        payable_status: c.body.amount >= 300 - 0.004 ? '已核销' : '部分核销',
      }),
    })
    const { w } = await mountApp('/payables')
    expect(w.find('h1').text()).toBe('应付台账')
    expect(w.text()).toContain('¥500')
    expect(w.text()).toContain('¥50')
    expect(w.text()).toContain('¥450')
    expect(w.text()).toContain('CS-1')
    expect(w.text()).toContain('PY-202612-0001')  // 应付编号独立于计提单号展示
    expect(w.text()).toContain('德诚代理')
    expect(w.text()).toContain('待核销 / 部分核销 / 已核销')
    // 表头列序：应付编号 / 类型 / 计提单 / 收款人 / 科目 / 计提时间 / 应付 / 已付 / 未付 / 状态 / 操作
    expect(w.findAll('.mx-wrap table.tb thead th').map((th) => th.text()))
      .toEqual(['应付编号', '类型', '计提单', '收款人', '科目', '计提时间', '应付', '已付', '未付', '状态', '操作'])
    expect(w.findAll('tbody .lnk').map((x) => x.text())).toEqual(['核销', '核销'])
    // 总计行留在表内 tfoot：6 + 3 + 2 = 11 列，金额与应付/已核销/未核销列一一对齐
    const totalCells = w.findAll('.mx-wrap table.tb tfoot tr td')
    expect(totalCells.map((td) => td.attributes('colspan'))).toEqual(['6', undefined, undefined, undefined, '2'])
    expect(totalCells.slice(1, 4).map((td) => td.text())).toEqual(['¥500.00', '¥50.00', '¥450.00'])

    // 默认全额核销：金额预填未核销余额（可编辑），一次确认即可
    await w.findAll('tbody .lnk').find((x) => x.text() === '核销')!.trigger('click'); await settle()
    let spec = dialog.form!.spec
    expect(spec.title).toContain('核销 · CS-1')
    expect(spec.fields.map((f) => f.key)).toEqual(['amount', 'paid_date', 'voucher', 'remark'])
    expect(spec.fields[0].value).toBe('300.00')
    expect(spec.fields[0].disabled).not.toBe(true)
    expect(spec.fields[0].max).toBe(300)
    let v = { amount: '300', paid_date: '2026-12-13', voucher: 'PAY-9', remark: '结清' }
    expect(await spec.onSubmit!(v)).toBeUndefined()
    expect(calls.find((c) => c.path === '/payables/CS-1/write-off')!.body)
      .toEqual({ amount: 300, paid_date: '2026-12-13', voucher: 'PAY-9', remark: '结清' })
    dialog.form!.resolve(v); await settle()
    expect(dialog.toast).toContain('已核销')

    // 部分核销：同一入口，金额改小，不再提交 mode
    await w.findAll('tbody .lnk').find((x) => x.text() === '核销')!.trigger('click'); await settle()
    spec = dialog.form!.spec
    v = { amount: '100', paid_date: '2026-12-13', voucher: 'PAY-10', remark: '首付' }
    expect(await spec.onSubmit!(v)).toBeUndefined()
    const calls2 = calls.filter((c) => c.path === '/payables/CS-1/write-off')
    expect(calls2[calls2.length - 1].body)
      .toEqual({ amount: 100, paid_date: '2026-12-13', voucher: 'PAY-10', remark: '首付' })
    dialog.form!.resolve(v); await settle()
    expect(dialog.toast).toContain('已核销')
  })

  it('佣金页：总计行按 tfoot 对齐；操作仅确认/撤销，已核销不可撤回', async () => {
    const calls = mockApi({ ...common,
      'GET /commissions?page_size=200': () => ({ items: [
        { settle_no: 'CS-1', contract_id: 'HT-1', agent_id: 'A-1', fee_type: '中介费', amount: 300,
          paid: 0, outstanding: 300, status: '待确认' },
        { settle_no: 'CS-2', contract_id: 'HT-2', agent_id: 'A-1', fee_type: '招商服务费', amount: 200,
          paid: 0, outstanding: 200, status: '待结算' },
        { settle_no: 'CS-3', contract_id: 'HT-3', agent_id: 'A-1', fee_type: '中介费', amount: 100,
          paid: 40, outstanding: 60, status: '部分' },
      ], total: 3 }),
      'GET /contracts?page_size=200': () => ({ items: [], total: 0 }),
    })
    const { w } = await mountApp('/commissions')
    expect(w.text()).toContain('招商可反馈金额错误')
    // 表头「费种」已改为「科目」
    expect(w.findAll('.mx-wrap table.tb thead th').map((th) => th.text()))
      .toEqual(['计提单', '合同', '渠道 / 中介', '科目', '基数（不含税）', '金额（不含税）', '未付（不含税）', '状态', '操作'])
    expect(w.text()).not.toContain('费种')
    // 总计行留在表内 tfoot：colspan5 + 金额 + 未付 + colspan2 = 9 列，合计与表头列一一对齐
    const totalCells = w.findAll('.mx-wrap table.tb tfoot tr td')
    expect(totalCells.map((td) => td.attributes('colspan'))).toEqual(['5', undefined, undefined, '2'])
    expect(totalCells.slice(1, 3).map((td) => td.text())).toEqual(['¥600.00', '¥560.00'])
    // 待确认=确认，待结算未核销=撤销，部分（已核销）=无操作
    expect(w.findAll('tbody .op .lnk').map((x) => x.text())).toEqual(['确认', '撤销'])
    expect(w.findAll('tbody .op .mut').length).toBe(1)
    await w.findAll('tbody .op .lnk').find((x) => x.text() === '确认')!.trigger('click'); await settle()
    expect(calls.find((c) => c.path === '/commissions/CS-1/confirm')).toBeTruthy()
    await w.findAll('tbody .op .lnk').find((x) => x.text() === '撤销')!.trigger('click'); await settle()
    expect(calls.find((c) => c.path === '/commissions/CS-2/revoke')).toBeTruthy()
    expect(calls.some((c) => c.path.includes('/settle'))).toBe(false)
  })

  it('带 writeoff 从佣金页跳来时，应付台账直接打开核销弹层', async () => {
    mockApi(common)
    const { w } = await mountApp('/payables?q=CS-1&writeoff=1')
    await settle()
    expect(w.find('h1').text()).toBe('应付台账')
    expect(dialog.form!.spec.title).toContain('核销 · CS-1')
    expect(dialog.form!.spec.fields[0].disabled).not.toBe(true)
    expect(dialog.form!.spec.fields[0].value).toBe('300.00')
  })

  it('纠错闭环：招商对待确认单只可反馈金额错误；财务对有异议单可更正金额', async () => {
    const perms = ['contract.view:full', 'commission.view:read', 'commission.feedback:full']
    const calls = mockApi({ ...common,
      'GET /auth/me': () => ME(perms, { name: '张招商', role: '招商' }),
      'GET /commissions?page_size=200': () => ({ items: [
        { settle_no: 'CS-1', contract_id: 'HT-1', agent_id: 'A-1', fee_type: '中介费', amount: 300,
          paid: 0, outstanding: 300, status: '待确认', dispute_reason: null, amount_original: null },
        { settle_no: 'CS-2', contract_id: 'HT-2', agent_id: 'A-1', fee_type: '中介费', amount: 200,
          paid: 0, outstanding: 200, status: '待确认', dispute_reason: '费率错误', dispute_by: '张招商',
          amount_original: 200 },
      ], total: 2 }),
      'GET /contracts?page_size=200': () => ({ items: [], total: 0 }),
      'POST /commissions/CS-1/feedback': () => ({ ok: true }),
      'POST /commissions/CS-2/amend': (c) => ({ ok: true, amount: c.body.amount }),
    })
    // 招商视角：无计提/确认/更正按钮，待确认单有「反馈金额错误 / 修改反馈」；异议行显示标记
    document.body.innerHTML = ''; sessionStorage.clear()
    const { w } = await mountApp('/commissions')
    expect(w.findAll('.pagehead .acts .lnk').length).toBe(0)
    expect(w.findAll('.pagehead .acts button').map((b) => b.text())).toEqual(['导出 CSV'])
    expect(w.text()).toContain('金额异议')
    const zsLinks = w.findAll('tbody .op .lnk').map((x) => x.text())
    expect(zsLinks).toEqual(['反馈金额错误', '修改反馈'])
    await w.findAll('tbody .op .lnk').find((x) => x.text() === '反馈金额错误')!.trigger('click'); await settle()
    let spec = dialog.form!.spec
    expect(spec.title).toContain('反馈金额错误 · CS-1')
    expect(spec.fields.map((f) => f.key)).toEqual(['reason'])
    expect(spec.fields[0].required).toBe(true)
    expect(await spec.onSubmit!({ reason: '费率应为 0.8' })).toBeUndefined()
    // 校验 body 仅带 reason；resolve 触发展示成功提示并刷新
    dialog.form!.resolve({ reason: '费率应为 0.8' }); await settle()
    expect(calls.find((c) => c.path === '/commissions/CS-1/feedback')!.body).toEqual({ reason: '费率应为 0.8' })

    // 财务视角：有待确认异议单时才出现「更正金额」；反馈原因带入说明，提交 amount + reason
    document.body.innerHTML = ''; sessionStorage.clear()
    const calls2 = mockApi({ ...common,
      'GET /commissions?page_size=200': () => ({ items: [
        { settle_no: 'CS-2', contract_id: 'HT-2', agent_id: 'A-1', fee_type: '中介费', amount: 200,
          paid: 0, outstanding: 200, status: '待确认', dispute_reason: '费率错误', dispute_by: '张招商',
          amount_original: 250 },
      ], total: 1 }),
      'GET /contracts?page_size=200': () => ({ items: [], total: 0 }),
      'POST /commissions/CS-2/amend': (c) => ({ ok: true, amount: c.body.amount }),
    })
    const { w: w2 } = await mountApp('/commissions')
    const cwLinks = w2.findAll('tbody .op .lnk').map((x) => x.text())
    expect(cwLinks).toEqual(['更正金额', '确认'])
    expect(w2.text()).toContain('已更正 · 原 ¥250.00')
    await w2.findAll('tbody .op .lnk').find((x) => x.text() === '更正金额')!.trigger('click'); await settle()
    spec = dialog.form!.spec
    expect(spec.title).toContain('更正金额 · CS-2')
    expect(spec.sub).toContain('费率错误')
    expect(spec.fields.map((f) => f.key)).toEqual(['amount', 'reason'])
    expect(spec.fields[0].value).toBe('200')
    const v = { amount: '180', reason: '按补充协议更正' }
    expect(await spec.onSubmit!(v)).toBeUndefined()
    dialog.form!.resolve(v); await settle()
    expect(calls2.find((c) => c.path === '/commissions/CS-2/amend')!.body)
      .toEqual({ amount: 180, reason: '按补充协议更正' })
  })
})

describe('应付台账 · 押金退还单', () => {
  it('展示押金退款单类型，操作为「登记退款」，退款核销走同一弹窗与接口', async () => {
    const REFUND_ROW = {
      settle_no: 'TK-2026-001', payable_no: 'PY-202612-0002', contract_id: 'HT-3', tenant: '客户丙',
      agent_id: null, fee_type: '押金退还', type: '押金退还', refund: true,
      accrual_date: '2026-12-20', amount: 500, paid: 0, outstanding: 500, payable_status: '待核销',
    }
    const calls = mockApi({ ...common, 'GET /payables?page_size=200': () => ({ items: [REFUND_ROW], total: 1,
      totals: { payable: 500, paid: 0, outstanding: 500 } }),
      'POST /payables/TK-2026-001/write-off': (c: any) => ({ ...REFUND_ROW, paid: c.body.amount,
        outstanding: 500 - c.body.amount, payable_status: '部分核销' }) })
    const { w } = await mountApp('/payables')
    expect(w.text()).toContain('押金退还')
    expect(w.text()).toContain('TK-2026-001')
    expect(w.text()).toContain('PY-202612-0002')
    expect(w.findAll('tbody .lnk').map((x) => x.text())).toEqual(['登记退款'])
    // 类型筛选可选
    expect(w.findAll('.filters select').map((s) => s.findAll('option').map((o) => o.text())).flat())
      .toContain('押金退还')
    await w.findAll('tbody .lnk')[0].trigger('click'); await settle()
    expect(dialog.form!.spec.title).toContain('核销 · TK-2026-001')
    expect(dialog.form!.spec.sub).toContain('应退')
    expect((dialog.form!.spec.fields[0] as any).max).toBe(500)
    const v = { amount: '200', paid_date: '2026-12-21', voucher: 'HK-9', remark: '' }
    expect(await dialog.form!.spec.onSubmit!(v)).toBeUndefined()
    expect(calls.find((c) => c.path === '/payables/TK-2026-001/write-off')!.body)
      .toEqual({ amount: 200, paid_date: '2026-12-21', voucher: 'HK-9', remark: '' })
    dialog.form!.resolve(v); await settle()
  })
})
