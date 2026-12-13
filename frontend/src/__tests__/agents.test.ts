// 中介与规则配置：中介费 + 招商服务费按中介独立维护；新增 / 编辑 / 删除 / 合作状态变更
import { beforeEach, describe, expect, it } from 'vitest'
import { dialog } from '../stores/dialog'
import { ME, mockApi, mountApp, settle } from './helpers'

beforeEach(() => { document.body.innerHTML = ''; sessionStorage.clear() })

const AGENT = {
  agent_id: 'A-1', agent: '德诚房地产代理', agent_type: '中介机构', settle_cycle: '季结',
  protection_days: 180, is_exclusive: false, is_active: true,
  agent_svc_days: { first: 45, renew: 20 },
  fee_rule: { months: 1.5, renew_pct: 50, gap_days: 90 },
}
const ALL_PERMS = ['receivable.manage:full', 'agent.add:full', 'agent.edit:full', 'agent.delete:full', 'agent.status:full']

function handlers(perms = ALL_PERMS) {
  return {
    'GET /auth/me': () => ME(perms),
    'GET /reminders': () => ({ items: [], unread: 0 }),
    'GET /agents': () => [AGENT],
    'GET /commissions?page_size=200': () => ({ items: [], total: 0 }),
    'PUT /agents/A-1/fee-rule': () => ({ months: 2, renew_pct: 60, gap_days: 120, agent_svc_days: { first: 60, renew: 25 } }),
  }
}

async function openDetail(w: any) {
  await w.findAll('tbody .row-click')[0].trigger('click'); await settle()
}

describe('中介与规则配置', () => {
  it('编辑规则同时包含中介费与招商服务费首签 / 续签天数；不再有全局规则版本区块接口', async () => {
    const calls = mockApi(handlers())
    const { w } = await mountApp('/agents')
    expect(w.find('h1').text()).toBe('中介与规则配置')
    expect(w.text()).toContain('首签 1.5 月 / 续约 50%')
    expect(w.text()).not.toContain('中介费规则版本（全局）')
    expect(calls.some((c) => c.path.includes('agency-fee-rules'))).toBe(false)

    await openDetail(w)
    expect(w.text()).toContain('首签 1.5 个月 / 续约 50% / 判定间隔 90 天')
    await w.findAll('button').find((b) => b.text() === '编辑规则')!.trigger('click'); await settle()

    const spec = dialog.form!.spec
    expect(spec.fields.map((f) => f.key)).toEqual([
      'fee_months', 'fee_renew_pct', 'fee_gap_days', 'svc_first', 'svc_renew',
    ])
    expect(spec.fields.map((f) => f.section)).toEqual([
      '中介费规则', '中介费规则', '中介费规则', '招商服务费规则', '招商服务费规则',
    ])
    expect(spec.fields.map((f) => f.label)).toContain('首签天数')
    expect(spec.fields.map((f) => f.label)).toContain('续签天数')
    const v = { fee_months: '2', fee_renew_pct: '60', fee_gap_days: '120', svc_first: '60', svc_renew: '25' }
    expect(await spec.onSubmit!(v)).toBeUndefined()
    expect(calls.find((c) => c.method === 'PUT' && c.path === '/agents/A-1/fee-rule')!.body).toEqual({
      fee_rule: { months: 2, renew_pct: 60, gap_days: 120 },
      agent_svc_days: { first: 60, renew: 25 },
    })
    dialog.form!.resolve(v); await settle()
    expect(dialog.toast).toBe('中介费与招商服务费规则已保存')
  })

  it('编辑资料只含基础信息；删除与停用须确认后调用对应接口', async () => {
    const calls = mockApi({ ...handlers(),
      'PUT /agents/A-1': () => ({ ...{}, agent_id: 'A-1' }),
      'DELETE /agents/A-1': () => undefined,
      'PUT /agents/A-1/status': () => ({ is_active: false }),
    })
    const { w } = await mountApp('/agents')
    await openDetail(w)

    await w.findAll('button').find((b) => b.text() === '编辑资料')!.trigger('click'); await settle()
    expect(dialog.form!.spec.fields.map((f) => f.key)).toEqual([
      'agent', 'agent_type', 'settle_cycle', 'protection_days', 'is_exclusive',
    ])
    dialog.form!.resolve(null); await settle()

    await w.findAll('button').find((b) => b.text() === '停用合作')!.trigger('click'); await settle()
    expect(dialog.confirm!.message).toContain('停用')
    dialog.confirm!.resolve(true); await settle()
    expect(calls.find((c) => c.method === 'PUT' && c.path === '/agents/A-1/status')!.body).toEqual({ is_active: false })
    expect(dialog.toast).toBe('已停用合作')

    await w.findAll('button').find((b) => b.text() === '删除')!.trigger('click'); await settle()
    expect(dialog.confirm!.danger).toBe(true)
    dialog.confirm!.resolve(true); await settle()
    expect(calls.some((c) => c.method === 'DELETE' && c.path === '/agents/A-1')).toBe(true)
    expect(dialog.toast).toBe('中介已删除')
  })

  it('按钮按中介权限项显示，无权限时不出现新增 / 删除 / 停用', async () => {
    mockApi(handlers(['receivable.manage:full']))
    const { w } = await mountApp('/agents')
    expect(w.findAll('.pagehead button').some((b) => b.text().includes('新增中介'))).toBe(false)
    await openDetail(w)
    expect(w.findAll('button').some((b) => b.text() === '编辑资料')).toBe(false)
    expect(w.findAll('button').some((b) => b.text() === '编辑规则')).toBe(false)
    expect(w.findAll('button').some((b) => b.text() === '停用合作')).toBe(false)
    expect(w.findAll('button').some((b) => b.text() === '删除')).toBe(false)
  })
})
