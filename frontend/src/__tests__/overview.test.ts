// 概览日期筛选、KPI 联动与可视化的纯函数 / 页面测试
import { describe, it, expect, beforeEach } from 'vitest'
import { resolveRange, summarize, inRange, PRESETS } from '../lib/overview'
import { mockApi, mountApp, settle, ME } from './helpers'

beforeEach(() => { document.body.innerHTML = ''; sessionStorage.clear() })

describe('概览日期区间解析与统计', () => {
  const today = '2026-12-13'
  const custom = { from: '2026-03-01', to: '2026-09-30' }

  it('快捷项：本月 / 今年 / 全部 / 近3月 / 近6月', () => {
    expect(resolveRange('month', today, custom)).toEqual({ from: '2026-12-01', to: today })
    expect(resolveRange('year', today, custom)).toEqual({ from: '2026-01-01', to: today })
    expect(resolveRange('all', today, custom)).toEqual({ from: '2000-01-01', to: '2100-12-31' })
    expect(resolveRange('q3', today, custom)).toEqual({ from: '2026-09-01', to: today })
    expect(resolveRange('h6', today, custom)).toEqual({ from: '2026-06-01', to: today })
    expect(PRESETS.map((p) => p.key)).toEqual(['month', 'q3', 'h6', 'year', 'all', 'custom'])
  })

  it('自定义区间优先采用用户填的起止日', () => {
    expect(resolveRange('custom', today, custom)).toEqual(custom)
  })

  it('日期落在区间边界内外判定正确', () => {
    const r = { from: '2026-05-01', to: '2026-08-31' }
    expect(inRange('2026-05-01', r)).toBe(true)
    expect(inRange('2026-08-31', r)).toBe(true)
    expect(inRange('2026-04-30', r)).toBe(false)
    expect(inRange(null, r)).toBe(false)
  })

  it('KPI 与图表按区间联动：合同相交、账单按应付日归集', () => {
    const contracts = [
      { lc: 'leasing', rent_start: '2026-05-01', end_date: '2027-04-30', area: 100 },
      { lc: 'leased', rent_start: '2025-01-01', end_date: '2025-12-31', area: 50 },
      { lc: 'pending_sign', rent_start: '2026-06-01', end_date: '2027-05-31', area: 80 },
    ]
    const bills = [
      { due_date: '2026-05-05', amount: 100, received: 100, outstanding: 0, bill_status: 'paid' },
      { due_date: '2026-07-05', amount: 200, received: 50, outstanding: 150, bill_status: 'overdue' },
      { due_date: '2026-11-05', amount: 300, received: 0, outstanding: 300, bill_status: 'pending' },
    ]
    const s = summarize(contracts, bills, { from: '2026-05-01', to: '2026-08-31' })
    // 两份合同履约期与区间相交；其中仅 leasing 算在租
    expect(s.activeContracts).toBe(1)
    expect(s.activeArea).toBe(100)
    expect(s.byLc.reduce((a, x) => a + x.count, 0)).toBe(2)
    // 两张 5-8 月账单纳入，11 月排除
    expect(s.inRangeBills).toBe(2)
    expect(s.due).toBe(300)
    expect(s.received).toBe(150)
    expect(s.outstanding).toBe(150)
    expect(s.overdueCount).toBe(1)
    expect(s.recoverRate).toBeCloseTo(0.5)
    expect(s.monthly.map((m) => m.month)).toEqual(['2026-05', '2026-07'])
    expect(s.billMix.map((x) => x.key).sort()).toEqual(['overdue', 'paid'])

    const wide = summarize(contracts, bills, { from: '2026-01-01', to: '2026-12-31' })
    expect(wide.due).toBe(600)
    expect(wide.monthly).toHaveLength(3)
  })
})

describe('概览页交互', () => {
  const common = {
    'GET /auth/me': () => ME(),
    'GET /reminders': () => ({ items: [], unread: 0, total: 0 }),
    'GET /contracts': () => ({ items: [
      { contract_no: '2026-001', lc: 'leasing', rent_start: '2026-01-01', end_date: '2027-12-31', area: 120, tenant: 'A', unit_summary: '1|1|101' },
    ], total: 1 }),
    'GET /receivables': () => ({ items: [
      { bill_no: 'BL-1', due_date: '2026-05-05', amount: 100, received: 100, outstanding: 0, bill_status: 'paid', overdue_days: 0, tenant: 'A' },
      { bill_no: 'BL-2', due_date: '2026-11-05', amount: 200, received: 0, outstanding: 200, bill_status: 'overdue', overdue_days: 38, tenant: 'A' },
    ], total: 2 }),
    'GET /units': () => [],
  }

  it('默认按今年统计，切换快捷 / 自定义区间后 KPI 联动变化', async () => {
    mockApi(common)
    const { w } = await mountApp('/')
    await settle()
    expect(w.find('.ov-filter').exists()).toBe(true)
    // 概览页不再提供「新增合同」入口，仅保留刷新
    expect(w.find('.pagehead .acts').text()).toBe('刷新')
    expect(w.text()).not.toContain('新增合同')
    expect(w.find('.sbtn.on').text()).toBe('今年')
    // 今年含两张账单：应收 300、未收 200
    expect(w.text()).toContain('¥300')
    expect(w.text()).toContain('¥200')
    expect(w.findAll('.ov-bars .ov-col').length).toBe(2)
    expect(w.find('.ov-donut').exists()).toBe(true)
    expect(w.find('.ov-lcs').text()).toContain('在租')

    // 切自定义：只有点击后日期输入框才出现，起止默认今天 → 无账单
    await w.findAll('.sbtn').find((b) => b.text() === '自定义')!.trigger('click')
    await settle()
    expect(w.find('.sbtn.on').text()).toBe('自定义')
    expect(w.findAll('.ov-date').length).toBe(2)
    // 把区间改回覆盖 5 月与 11 月账单
    const [from, to] = w.findAll('.ov-date')
    await from.setValue('2026-01-01')
    await to.setValue('2026-12-31')
    await settle()
    expect(w.text()).toContain('¥300')

    // 切「全部」再切回，日期输入框消失
    await w.findAll('.sbtn').find((b) => b.text() === '全部')!.trigger('click')
    await settle()
    expect(w.findAll('.ov-date').length).toBe(0)
    expect(w.text()).toContain('¥300')
  })

  it('图表随区间变化：选本月（无账单）时显示空态', async () => {
    mockApi(common)
    const { w } = await mountApp('/')
    await settle()
    await w.findAll('.sbtn').find((b) => b.text() === '本月')!.trigger('click')
    await settle()
    expect(w.find('.ov-bars').text()).toContain('当前区间没有账单')
  })
})
