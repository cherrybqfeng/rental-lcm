// 新建合同向导：状态、优惠解析、校验与提交载荷（纯函数）
import { isDate, type Any } from './forms'

export interface Concession { kind: string; months?: number; per_sqm?: number; pct?: number }

export interface WizardBilling {
  entityId: number | null
  accountId: number | null
  taxRateId: number | null
  needInvoice: boolean
}

export interface WizardState {
  billing: WizardBilling
  tenant: Any | null
  units: { unit_id: string; rent_area: number }[]
  dates: Record<string, string>
  quarterly: number
  contractArea: number | null        // 合同面积（㎡），手动录入
  escalationPct: number
  escalationBase: string
  propertyUnitPrice: number          // 物业费（元/㎡·月，不含税），新建预填 8
  propertyArea: number | null        // 物业计算面积（㎡）；界面默认随合同面积预填，留空时由调用方决定是否回退
  chips: string[]
  freeMode: string              // 租金免租处理方式：字典编码（front_zero / back_zero / spread）
  propFreeMode: string          // 物业免租处理方式：字典编码，与租金独立
  payTerms: string  // 付款方式字典编码
  depositMonths: number
}

export const DATE_FIELDS: { key: string; label: string; required: boolean }[] = [
  { key: 'sign_date', label: '签约日', required: true },
  { key: 'effective_date', label: '生效日', required: true },
  { key: 'delivery_date', label: '交付日', required: false },
  { key: 'acceptance_date', label: '验收完成日', required: false },
  { key: 'fit_out_from', label: '装修期起', required: false },
  { key: 'fit_out_to', label: '装修期止', required: false },
  { key: 'free_start', label: '免租期起', required: false },
  { key: 'free_end', label: '免租期止', required: false },
  { key: 'rent_start', label: '起租日', required: true },
  { key: 'end_date', label: '到期日', required: true },
]

export const PROP_DATE_FIELDS: { key: string; label: string; required: boolean }[] = [
  { key: 'prop_start_date', label: '起算日（默认=生效日）', required: true },
  { key: 'prop_end_date', label: '到期日（默认=租期到期日）', required: false },
]

export const ALL_DATE_FIELDS = [...DATE_FIELDS, ...PROP_DATE_FIELDS]

export const CONCESSION_OPTIONS: { label: string; c: Concession }[] = [
  { label: '起租免租 3 个月', c: { kind: '免租', months: 3 } },
  { label: '起租免租 2 个月', c: { kind: '免租', months: 2 } },
  { label: '装修补贴 150 元/㎡', c: { kind: '装修补贴', per_sqm: 150 } },
  { label: '年付 97 折', c: { kind: '年付折扣', pct: 0.03 } },
  { label: '递增冻结', c: { kind: '递增冻结' } },
  { label: '物业减免', c: { kind: '物业减免' } },
  { label: '押金减半', c: { kind: '押金减半' } },
]

export const PAY_TERMS_DEFAULTS = [
  { code: '押一付一', deposit_months: 1, cycle_months: 1 },
  { code: '押一付三', deposit_months: 1, cycle_months: 3 },
  { code: '押二付三', deposit_months: 2, cycle_months: 3 },
  { code: '押三付一', deposit_months: 3, cycle_months: 1 },
  { code: '押三付三', deposit_months: 3, cycle_months: 3 },
  { code: '押三付六', deposit_months: 3, cycle_months: 6 },
]

export const totalArea = (s: WizardState) => s.units.reduce((a, u) => a + u.rent_area, 0)
/** 物业计算面积：优先取手工值，否则取合同面积（不再默认取计租面积） */
export const propertyArea = (s: WizardState): number | null => s.propertyArea ?? s.contractArea ?? null
export const propertyMonthly = (s: WizardState) => +(s.propertyUnitPrice * (propertyArea(s) ?? 0)).toFixed(2)
/** 挂牌单价（元/㎡/天）：由季度租金折算，与服务端 monthly_rent → price_day 同口径 */
export function listPrice(s: WizardState): number {
  const a = totalArea(s)
  return a > 0 && s.quarterly > 0 ? ((s.quarterly / 3) * 12) / 365 / a : 0
}

export function nextDay(date: string): string {
  return new Date(Date.parse(date + 'T00:00:00Z') + 864e5).toISOString().slice(0, 10)
}

/** 按日历月展示免租 X：满一个日历月显示为「N 个月」，不足则显示「N 天」。底层仍按天数计算。 */
export function freeSpanLabel(days: number, base: string): string {
  if (!(days > 0) || !base) return '0 天'
  const s = new Date(Date.parse(base + 'T00:00:00Z'))
  let months = 0
  let cursor = new Date(s.getTime())
  let rest = days
  for (let i = 0; i < 600; i++) {
    const nxt = new Date(Date.UTC(cursor.getUTCFullYear(), cursor.getUTCMonth() + 1, cursor.getUTCDate()))
    const step = Math.round((nxt.getTime() - cursor.getTime()) / 864e5)
    if (step <= 0 || rest - step < 0) break
    cursor = nxt
    months++
    rest -= step
  }
  if (months > 0) return `${months} 个月${rest > 0 ? ` ${rest} 天` : ''}`
  return `${days} 天`
}

/** 租金免租天数：由第 4 步免租期起止日期闭区间计算。 */
export function rentFreeDays(s: WizardState): number {
  const a = s.dates.free_start, b = s.dates.free_end
  if (!a || !b || !isDate(a) || !isDate(b)) return 0
  const days = Math.round((Date.parse(b + 'T00:00:00Z') - Date.parse(a + 'T00:00:00Z')) / 864e5) + 1
  return days > 0 ? days : 0
}

/** 物业免租天数：生效日 − 物业起算日（>0 生效），与租金独立。 */
export function propFreeDays(s: WizardState): number {
  const eff = s.dates.effective_date
  const ps = s.dates.prop_start_date || eff
  if (!eff || !ps || !isDate(eff) || !isDate(ps)) return 0
  const days = Math.round((Date.parse(eff + 'T00:00:00Z') - Date.parse(ps + 'T00:00:00Z')) / 864e5)
  return days > 0 ? days : 0
}

/** 向导本地暂存快照：仅存纯数据，恢复时用 Object.assign 回填 reactive 状态 */
export interface WizardDraft {
  step: number
  state: WizardState
  texts: { quarterly: string; propertyArea: string; contractArea: string }
  savedAt: number
}

/** 是否已有实质填写（用于判断要不要提示恢复 / 要不要写入暂存）。sign_date 默认带当天日期，不计入 */
export function draftHasContent(d: WizardDraft | null | undefined): boolean {
  if (!d?.state) return false
  const s = d.state
  const dates = s.dates ?? {}
  const otherDates = Object.keys(dates).some((k) => k !== 'sign_date' && !!dates[k])
  return !!(s.tenant || (s.units && s.units.length) || (s.quarterly > 0)
    || (s.contractArea != null) || (s.propertyUnitPrice > 0) || (s.propertyArea != null)
    || otherDates || (s.chips && s.chips.length) || d.step > 1)
}

export function validateWizard(s: WizardState, skipFields: string[] = []): string[] {
  const out: string[] = []
  if (!s.billing?.entityId) out.push('请选择合作主体')
  if (!s.billing?.accountId) out.push('请选择收款账号')
  if (!s.tenant) out.push('请选择客户')
  else if (s.tenant.source_channel === '中介' && !s.tenant.source_agent_id) out.push('客户获客渠道为中介但未绑定中介，请先到客户档案维护')
  else if (s.tenant.blacklist_flag) out.push('黑名单客户不得新建合同')
  else if (['未查', '拒绝'].includes(s.tenant.kyc_status)) out.push('客户准入未通过')
  if (!s.units.length) out.push('请选择房号')
  for (const f of ALL_DATE_FIELDS) {
    if (skipFields.includes(f.key)) continue
    const v = (s.dates[f.key] ?? '').trim()
    if (f.required && !v) out.push(`请填写${f.label.split('（')[0]}`)
    else if (v && !isDate(v)) out.push(`${f.label.split('（')[0]}格式须为 YYYY-MM-DD`)
  }
  if (!(s.quarterly > 0)) out.push('请填写季度租金')
  if (s.contractArea !== null && s.contractArea !== undefined && !(s.contractArea > 0)) out.push('合同面积须大于 0')
  if ((s.propertyUnitPrice ?? 0) < 0) out.push('物业费不得为负数')
  if (s.propertyArea !== null && s.propertyArea !== undefined && !(s.propertyArea > 0)) out.push('物业计算面积须大于 0')
  return out
}

/** 实时测算齐备条件：只校验下列 8 项，合作主体 / 客户 / 房号 / 签约日 / 交付日均不参与 */
export const QUOTE_DATE_FIELDS: { key: string; label: string }[] = [
  { key: 'effective_date', label: '生效日' },
  { key: 'end_date', label: '到期日' },
  { key: 'rent_start', label: '起租日' },
  { key: 'prop_start_date', label: '起算日' },
]

/**
 * 实时测算专用校验：齐备 8 项即自动测算。
 * 1 生效日 2 到期日 3 起租日 4 起算日 5 季度租金 6 合同面积
 * 7 物业费（预填 8 元/㎡·月）8 计算面积（预填 = 合同面积）。
 * 交付日是非必填合同记录字段，既不参与金额测算，也不在测算面板阻断或触发重算。
 */
export function validateForQuote(s: WizardState): string[] {
  const out: string[] = []
  for (const f of QUOTE_DATE_FIELDS) {
    const v = ((s.dates ?? {})[f.key] ?? '').trim()
    if (!v) out.push(`请填写${f.label}`)
    else if (!isDate(v)) out.push(`${f.label}格式须为 YYYY-MM-DD`)
  }
  if (!(s.quarterly > 0)) out.push('请填写季度租金')
  if (!((s.contractArea ?? 0) > 0)) out.push('请填写合同面积')
  if (!(s.propertyUnitPrice > 0)) out.push('请填写物业费')
  if (!((propertyArea(s) ?? 0) > 0)) out.push('请填写计算面积')
  return out
}

export function buildPayload(s: WizardState): Any {
  const p: Any = {
    entity_id: s.billing?.entityId ?? null,
    account_id: s.billing?.accountId ?? null,
    // 不开票时适用税率固定 0%（不生成税金账单），不提交所选税率字典
    tax_rate_id: s.billing?.needInvoice ? (s.billing?.taxRateId ?? null) : null,
    need_invoice: !!s.billing?.needInvoice,
    tenant_id: s.tenant?.tenant_id,
    // 成交渠道由客户「获客渠道」绑定的中介带入，不允许在合同中另行指定
    agent_id: s.tenant?.source_agent_id ?? null,
    units: s.units, contract_area: s.contractArea ?? null, escalation_rate: s.escalationPct / 100,
    escalation_base: s.escalationBase,
    rent_concessions: s.chips.map((i) => CONCESSION_OPTIONS[Number(i)]?.c).filter(Boolean),
    quarterly_rent: s.quarterly, monthly_rent: +(s.quarterly / 3).toFixed(2),
    prop_unit_price: s.propertyUnitPrice, prop_area: propertyArea(s), prop_price_month: propertyMonthly(s),
    rent_free_mode: s.freeMode, prop_free_mode: s.propFreeMode,
    pay_terms: s.payTerms || '押三付三',
    deposit_months: s.depositMonths ?? 3,
  }
  for (const f of ALL_DATE_FIELDS) if (s.dates[f.key]) p[f.key] = s.dates[f.key]
  return p
}
