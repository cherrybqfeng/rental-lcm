// 中介 / 佣金 / 退租 绑定：标记、汇总、操作调用、403 画面。
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'
import App from '../App.vue'
import { renderAgents, agentRow } from '../bind/agents'
import { renderCommission, commRow, actionOf } from '../bind/commission'
import { renderExits, exitTip } from '../bind/exits'
import { denyScreen, initBinding } from '../bind'

const agent = (o: any = {}) => ({ agent_id: 'A-001', agent: 'XX代理', agent_type: '中介机构', settle_cycle: '季结', is_exclusive: false, protection_days: 180, ...o })
const comm = (o: any = {}) => ({
  settle_no: 'JT-1', agent_id: 'A-001', contract_id: 'C-100', fee_type: '中介费', basis_type: '月租金', basis: 38020.83, months: 1.5,
  days: null, amount: 57031.25, paid: 0, outstanding: 57031.25, status: '待确认', first_sign: true, reverse_ref: null, ...o,
})

beforeEach(() => { document.body.innerHTML = ''; sessionStorage.clear() })

describe('中介', () => {
  it('行：9 列、保护期换算月、累计佣金', () => {
    const tr = agentRow(agent(), 100000)
    expect(tr.className).toBe('agt-row')
    expect(tr.children.length).toBe(9)
    expect(tr.children[4].textContent).toBe('6 个月')
    expect(tr.children[7].textContent).toBe('¥100,000.00')
    expect(tr.querySelector('b')!.textContent).toBe('XX代理')
  })
  it('汇总：累计 / 待付排除作废；规则版本表；演示详情被清掉', () => {
    mount(App, { attachTo: document.body })
    renderAgents(document, [agent(), agent({ agent_id: 'A-002', agent: 'B' })],
      [comm(), comm({ amount: 1000, outstanding: 1000, status: '作废', settle_no: 'JT-2' })],
      [{ version_no: 1, months: 1, renew_pct: 50, effective_from: '2020-01-01', effective_to: '2023-12-31' },
        { version_no: 2, months: 1.5, renew_pct: 50, effective_from: '2024-01-01', effective_to: null }])
    expect(document.querySelectorAll('#sc-agent tr.agt-row').length).toBe(2)
    expect(document.querySelector('#sc-agent .pagehead .sub')!.textContent).toContain('在册 2 家')
    expect(document.querySelector('#sc-agent .pagehead .sub')!.textContent).toContain('累计计提 ¥57,031.25')
    expect(document.querySelectorAll('#sc-agent tr.agt-row')[0].children[7].textContent).toBe('¥57,031.25')
    const rule = Array.from(document.querySelectorAll('#sc-agent table.tb')).find((t) => t.querySelector('th')!.textContent === '版本')!
    expect(rule.querySelectorAll('tbody tr').length).toBe(2)
    expect(rule.querySelectorAll('tbody tr')[1].textContent).toContain('生效中')
    expect(document.querySelectorAll('#sc-agent .agt-detail').length).toBe(1)
  })
  it('名称按文本写入', () => {
    expect(agentRow(agent({ agent: '<img src=x>' }), 0).querySelector('img')).toBeNull()
  })
})

describe('佣金', () => {
  it('状态 → 操作', () => {
    expect(actionOf('待确认')).toBe('confirm')
    expect(actionOf('待结算')).toBe('settle')
    expect(actionOf('部分')).toBe('settle')
    expect(actionOf('结清')).toBeNull()
  })
  it('行与两张费用卡', () => {
    const tr = commRow(comm(), () => 'XX代理')
    expect(tr.children[3].textContent).toBe('月租金 × 1.5')
    expect(tr.children[6].textContent).toBe('确认')
    mount(App, { attachTo: document.body })
    renderCommission(document, [comm(), comm({ settle_no: 'JT-2', fee_type: '招商服务费', basis: 2.28, days: 45, months: null, amount: 51300 })], [agent()])
    expect(document.querySelectorAll('#sc-commission table.tb tbody tr').length).toBe(2)
    expect(document.querySelector('#sc-commission .pagehead h1')!.textContent).toBe('佣金计提 · 合同 C-100')
    const cards = document.querySelectorAll('#sc-commission .grid2 > .card')
    expect(cards[0].textContent).toContain('¥57,031.25')
    expect(cards[1].textContent).toContain('¥51,300.00')
    expect(cards[1].textContent).toContain('45 天')
  })
  it('确认 / 结算调用接口；结算需二次确认', async () => {
    mount(App, { attachTo: document.body })
    sessionStorage.setItem('lcm.token', 't')
    const calls: any[] = []
    let rows = [comm(), comm({ settle_no: 'JT-3', status: '待结算' })]
    vi.stubGlobal('fetch', vi.fn(async (url: string, init: any) => {
      calls.push({ m: init.method, u: url, b: init.body ? JSON.parse(init.body) : null })
      const j = (x: any) => new Response(JSON.stringify(x))
      if (url.includes('/auth/me')) return j({ user: { name: '张', role: '财务' } })
      if (url.includes('/commissions/')) { rows = rows.map((r) => (url.includes(r.settle_no) ? { ...r, status: '待结算' } : r)); return j({}) }
      if (url.includes('/commissions')) return j({ items: rows, total: rows.length })
      if (url.includes('/agents/agency-fee-rules')) return j([])
      if (url.includes('/agents')) return j([agent()])
      if (url.includes('/reminders/rules')) return j([])
      if (url.includes('/reminders')) return j({ items: [], unread: 0 })
      if (url.includes('/receivables')) return j({ items: [], total: 0, totals: { receivable: 0, received: 0, outstanding: 0 } })
      if (url.includes('/exits')) return j({ items: [], total: 0 })
      return j({ items: [], total: 0, summary: { area: 0 } })
    }))
    const conf = vi.spyOn(window, 'confirm').mockReturnValue(false)
    await initBinding()
    await vi.waitFor(() => expect(document.querySelectorAll('#sc-commission table.tb tbody tr').length).toBe(2))
    const ops = document.querySelectorAll<HTMLElement>('#sc-commission td[data-action]')
    ops[1].click() // 结算：拒绝确认 → 不请求
    expect(calls.some((c) => c.u.includes('/settle'))).toBe(false)
    conf.mockReturnValue(true)
    ops[1].click()
    await vi.waitFor(() => expect(calls.some((c) => c.u.endsWith('/commissions/JT-3/settle') && c.b.amount === 57031.25)).toBe(true))
    document.querySelectorAll<HTMLElement>('#sc-commission td[data-action="confirm"]')[0]?.click()
    await vi.waitFor(() => expect(calls.some((c) => c.u.endsWith('/commissions/JT-1/confirm'))).toBe(true))
  })
})

describe('退租', () => {
  const ex = (o: any = {}) => ({ no: 'TZ-1', reason: 'early', status: 'active', step: 3, ...o })
  it('提示语含步骤名并标注示例', () => {
    expect(exitTip(ex())).toContain('第 3 / 8 步「协商签署」')
    expect(exitTip(ex())).toContain('原型示例')
    expect(exitTip(ex({ status: 'done' }))).toContain('已办结')
  })
  it('chips 换成真实退租单；点击切换场景', () => {
    mount(App, { attachTo: document.body })
    const go = vi.fn()
    renderExits(document, [ex(), ex({ no: 'TZ-2', reason: 'breach', step: 8 }), ex({ no: 'TZ-0', status: 'done' })], go)
    const chips = document.querySelectorAll<HTMLElement>('#exitChips .chip')
    expect(chips.length).toBe(2)
    expect(chips[0].textContent).toBe('提前退租　TZ-1')
    expect(chips[0].classList.contains('on')).toBe(true)
    expect(go).toHaveBeenCalledWith('提前退租') // 渲染时即同步首个场景面板
    expect(document.querySelector('#sc-exit .pagehead .sub')!.textContent).toContain('进行中 2 张（提前退租 1 · 到期退租 0 · 违约清退 1）')
    chips[1].click()
    expect(go).toHaveBeenCalledWith('违约清退')
    expect(document.getElementById('exitTip')!.textContent).toContain('TZ-2')
    expect(chips[1].classList.contains('on')).toBe(true)
  })
})

describe('无权限画面', () => {
  it('403 时清掉演示内容并提示，保留页头', () => {
    mount(App, { attachTo: document.body })
    denyScreen('sc-exit')
    const main = document.querySelector('#sc-exit .main')!
    expect(main.children.length).toBe(2)
    expect(main.lastElementChild!.textContent).toContain('无权查看')
    expect(document.getElementById('exitChips')).toBeNull()
  })
})
