// 客户 / 台账 / 提醒绑定：标记同原型、汇总正确、按钮真实调用 API。
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'
import App from '../App.vue'
import { renderTenants, tenantRow } from '../bind/tenants'
import { renderLedger, billRow } from '../bind/ledger'
import { renderReminders, msgCard } from '../bind/reminders'
import { loadReminders, initBinding } from '../bind'

const tenant = (o: any = {}) => ({
  tenant_id: 'T-000001', name: '客户A', tenant_type: '公司', contact: '李经理', phone: '138****0000',
  credit_level: 'B', contract_count: 3, outstanding: 288328.13, ...o,
})
const bill = (o: any = {}) => ({
  bill_no: 'B1', tenant: '客户C', due_date: '2026-09-30', period_from: '2026-10-01', period_to: '2026-12-31',
  cat: '房租', amount: 15200, received: 0, outstanding: 15200, bill_status: 'overdue', overdue_days: 22, ...o,
})

describe('客户', () => {
  it('行结构与原型一致（7 列、名称+编号、联系人+掩码电话、等级徽标、未收配色）', () => {
    const tr = tenantRow(tenant())
    expect(tr.className).toBe('ten-row')
    expect(tr.children.length).toBe(7)
    expect(tr.children[0].innerHTML).toBe('<b>客户A</b><div class="mono" style="color:#8a96ad;font-size:10.5px">T-000001</div>')
    expect(tr.children[2].querySelector('br')).not.toBeNull()
    expect(tr.children[3].innerHTML).toBe('<span class="badge b-info">B</span>')
    expect(tr.children[5].getAttribute('style')).toBe('color:var(--bad);font-weight:700')
    expect(tenantRow(tenant({ outstanding: 0 })).children[5].getAttribute('style')).toBe('color:var(--ok)')
  })
  it('按文本写入，不解析 HTML；更新户数文案', () => {
    document.body.innerHTML = ''
    mount(App, { attachTo: document.body })
    renderTenants(document, { items: [tenant({ name: '<b onclick=x>' })], total: 1 })
    expect(document.querySelectorAll('#sc-tenant tbody.x, #sc-tenant tr.ten-row').length).toBeGreaterThanOrEqual(1)
    expect(document.querySelector('#sc-tenant .pagehead .sub')!.textContent!.startsWith('1 户')).toBe(true)
    expect(document.querySelector('#sc-tenant tr.ten-row b')!.textContent).toBe('<b onclick=x>')
  })
})

describe('台账', () => {
  it('状态徽标与逾期配色', () => {
    expect(billRow(bill()).children[7].innerHTML).toBe('<span class="badge b-bad">逾期 22 天</span>')
    expect(billRow(bill()).children[6].getAttribute('style')).toBe('color:var(--bad);font-weight:700')
    expect(billRow(bill({ bill_status: 'paid', outstanding: 0, received: 15200 })).children[7].textContent).toBe('已核销')
    expect(billRow(bill({ bill_status: 'partial' })).children[7].textContent).toBe('部分核销')
  })
  it('KPI 与合计行', () => {
    document.body.innerHTML = ''
    mount(App, { attachTo: document.body })
    renderLedger(document, {
      items: [bill(), bill({ bill_no: 'B2', amount: 100, received: 100, outstanding: 0, bill_status: 'paid' })],
      total: 2, totals: { receivable: 1000, received: 600, outstanding: 400 },
    })
    const k = [...document.querySelectorAll('#sc-ledger .kpis .kpi .v')].map((e) => e.textContent)
    expect(k).toEqual(['¥1,000.00', '¥600.00', '¥400.00', '40.0%'])
    expect(document.querySelectorAll('#sc-ledger table.tb:first-of-type tbody tr, #sc-ledger .card.t > table.tb tbody tr').length).toBeGreaterThanOrEqual(2)
    expect(document.querySelector('#sc-ledger table.tb tbody')!.children.length).toBe(2)
    expect(document.body.textContent).toContain('总计（本页 2 行 / 全量 2 行）')
  })
})

describe('提醒', () => {
  beforeEach(() => { document.body.innerHTML = ''; sessionStorage.clear() })
  it('消息卡与未读数', () => {
    const c = msgCard({ id: 1, category: '逾期 30 日', title: '客户C 已逾期', fire_date: '2026-10-22', read: false })
    expect(c.className).toBe('mp-card')
    expect(c.querySelector('.badge')!.className).toBe('badge b-bad')
    expect(c.textContent).toContain('10-22 08:00')
    mount(App, { attachTo: document.body })
    renderReminders(document, [{ name: 'R1', channels: ['站内', '小程序'], enabled: true }],
      { items: [{ id: 1, category: '到期 T−90', title: 't', fire_date: '2026-10-21', read: false }], unread: 5 })
    expect(document.getElementById('unreadN')!.textContent).toBe('5')
    expect(document.querySelectorAll('#msgList .mp-card').length).toBe(1)
    expect(document.querySelector('#sc-reminder tbody td:nth-child(2)')!.textContent).toBe('站内 + 小程序')
  })
  it('「全部标为已读」真实调用并刷新', async () => {
    mount(App, { attachTo: document.body })
    document.querySelectorAll('#sc-reminder [onclick]').forEach((e) => e.removeAttribute('onclick')) // 原型内联 onclick 依赖 legacy.js；测试不加载
    sessionStorage.setItem('lcm.token', 't')
    const calls: string[] = []
    let unread = 3
    vi.stubGlobal('fetch', vi.fn(async (url: string, init: any) => {
      calls.push(`${init.method} ${url}`)
      if (url.endsWith('/reminders/read-all')) { unread = 0; return new Response(null, { status: 204 }) }
      if (url.includes('/auth/me')) return new Response(JSON.stringify({ user: { name: '张', role: '财务' } }))
      if (url.includes('/reminders/rules')) return new Response('[]')
      if (url.includes('/reminders')) return new Response(JSON.stringify({ items: [], unread, total: 0 }))
      if (url.includes('/receivables')) return new Response(JSON.stringify({ items: [], total: 0, totals: { receivable: 0, received: 0, outstanding: 0 } }))
      return new Response(JSON.stringify({ items: [], total: 0, summary: { area: 0 } }))
    }))
    await initBinding()
    document.querySelectorAll<HTMLButtonElement>('#sc-reminder .pagehead .acts button')[1].click()
    await vi.waitFor(() => expect(calls).toContain('POST /api/v1/reminders/read-all'))
    await vi.waitFor(() => expect(document.getElementById('unreadN')!.textContent).toBe('0'))
    await loadReminders()
  })
})
