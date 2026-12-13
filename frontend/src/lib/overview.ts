// 概览页日期区间与统计的纯函数（无 DOM，便于单测）
import { LC } from './format'
import type { Any } from './forms'

export interface DateRange { from: string; to: string }
export type RangePreset = 'month' | 'q3' | 'h6' | 'year' | 'all' | 'custom'

export const PRESETS: { key: RangePreset; label: string }[] = [
  { key: 'month', label: '本月' },
  { key: 'q3', label: '近3月' },
  { key: 'h6', label: '近6月' },
  { key: 'year', label: '今年' },
  { key: 'all', label: '全部' },
  { key: 'custom', label: '自定义' },
]

const pad = (n: number) => String(n).padStart(2, '0')
const ymd = (d: Date) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
const num = (v: unknown) => Number(v ?? 0) || 0

/** 由快捷项 / 自定义起止解析出统计区间；自定义之外的终点都是「今天」 */
export function resolveRange(preset: RangePreset, today: string, custom: DateRange): DateRange {
  if (preset === 'custom') return { from: custom.from, to: custom.to }
  const [y, m] = today.split('-').map(Number)
  if (preset === 'month') return { from: `${y}-${pad(m)}-01`, to: today }
  if (preset === 'year') return { from: `${y}-01-01`, to: today }
  if (preset === 'all') return { from: '2000-01-01', to: '2100-12-31' }
  const back = preset === 'q3' ? 3 : 6
  return { from: ymd(new Date(y, m - 1 - back, 1)), to: today }
}

/** 日期串（YYYY-MM-DD）是否落在区间内 */
export function inRange(date: unknown, r: DateRange): boolean {
  const s = String(date ?? '')
  return !!s && s >= r.from && s <= r.to
}

export interface OverviewSummary {
  activeContracts: number
  activeArea: number
  due: number
  received: number
  outstanding: number
  recoverRate: number
  inRangeBills: number
  overdueCount: number
  monthly: { month: string; due: number; received: number }[]
  byLc: { lc: string; label: string; cls: string; count: number }[]
  billMix: { key: string; label: string; count: number }[]
}

const BILL_MIX: Record<string, [string, string]> = {
  paid: ['已核销', 'var(--ok)'],
  partial: ['部分核销', 'var(--warn)'],
  overdue: ['逾期', 'var(--bad)'],
  pending: ['待核销', 'var(--brand)'],
}

export function billColor(key: string): string {
  return BILL_MIX[key]?.[1] ?? '#8a96ad'
}

/**
 * 按区间汇总：合同按其履约期与区间是否相交纳入；账单按应付日落在区间内纳入。
 * monthly 最多保留最后 12 个月，避免「全部」区间下柱状图过密。
 */
export function summarize(contracts: Any[], bills: Any[], range: DateRange): OverviewSummary {
  const overlapping = contracts.filter(
    (c) => String(c.rent_start ?? '') <= range.to && String(c.end_date ?? '9999-12-31') >= range.from)
  const active = overlapping.filter((c) => ['leasing', 'amended'].includes(c.lc))
  const periodBills = bills.filter((b) => inRange(b.due_date, range))

  const due = periodBills.reduce((a, b) => a + num(b.amount), 0)
  const received = periodBills.reduce((a, b) => a + num(b.received), 0)
  const outstanding = periodBills.reduce((a, b) => a + num(b.outstanding), 0)

  const monthMap = new Map<string, { month: string; due: number; received: number }>()
  for (const b of periodBills) {
    const month = String(b.due_date).slice(0, 7)
    const row = monthMap.get(month) ?? { month, due: 0, received: 0 }
    row.due += num(b.amount)
    row.received += num(b.received)
    monthMap.set(month, row)
  }
  const monthly = [...monthMap.values()].sort((a, b) => a.month.localeCompare(b.month)).slice(-12)

  const lcMap = new Map<string, number>()
  for (const c of overlapping) lcMap.set(c.lc, (lcMap.get(c.lc) ?? 0) + 1)
  const byLc = [...lcMap.entries()]
    .map(([lc, count]) => ({ lc, label: LC[lc]?.[0] ?? lc, cls: LC[lc]?.[1] ?? 'b-gray', count }))
    .sort((a, b) => b.count - a.count)

  const mixMap = new Map<string, number>()
  for (const b of periodBills) mixMap.set(b.bill_status, (mixMap.get(b.bill_status) ?? 0) + 1)
  const billMix = [...mixMap.entries()].map(([key, count]) => ({ key, label: BILL_MIX[key]?.[0] ?? key, count }))

  return {
    activeContracts: active.length,
    activeArea: active.reduce((a, c) => a + num(c.area), 0),
    due, received, outstanding,
    recoverRate: due ? received / due : 0,
    inRangeBills: periodBills.length,
    overdueCount: periodBills.filter((b) => b.bill_status === 'overdue').length,
    monthly, byLc, billMix,
  }
}
