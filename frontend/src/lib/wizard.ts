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
  escalationPct: number
  escalationBase: string
  propertyUnitPrice: number          // 物业单价（元/㎡/月，不含税）
  propertyArea: number | null        // 物业计算面积（㎡），null = 同计租面积
  chips: string[]
  freeMode: string
  payTerms: string  // 付款方式字典编码
  depositMonths: number
}

export const DATE_FIELDS: { key: string; label: string; required: boolean }[] = [
  { key: 'sign_date', label: '签约日', required: true },
  { key: 'effective_date', label: '生效日', required: true },
  { key: 'delivery_date', label: '交付日', required: true },
  { key: 'acceptance_date', label: '验收完成日', required: false },
  { key: 'fit_out_from', label: '装修期起', required: false },
  { key: 'fit_out_to', label: '装修期止', required: false },
  { key: 'free_start', label: '免租期起', required: false },
  { key: 'free_end', label: '免租期止', required: false },
  { key: 'rent_start', label: '起租日', required: true },
  { key: 'end_date', label: '到期日', required: true },
]

export const PROP_DATE_FIELDS: { key: string; label: string; required: boolean }[] = [
  { key: 'prop_start_date', label: '起算日（默认 = 租期生效日）', required: false },
  { key: 'prop_end_date', label: '到期日（默认 = 租期到期日）', required: false },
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
/** 物业计算面积：留空表示与计租面积一致 */
export const propertyArea = (s: WizardState) => s.propertyArea ?? totalArea(s)
export const propertyMonthly = (s: WizardState) => +(s.propertyUnitPrice * propertyArea(s)).toFixed(2)
/** 挂牌单价（元/㎡/天）：由季度租金折算，与服务端 monthly_rent → price_day 同口径 */
export function listPrice(s: WizardState): number {
  const a = totalArea(s)
  return a > 0 && s.quarterly > 0 ? ((s.quarterly / 3) * 12) / 365 / a : 0
}

export function nextDay(date: string): string {
  return new Date(Date.parse(date + 'T00:00:00Z') + 864e5).toISOString().slice(0, 10)
}

export function validateWizard(s: WizardState): string[] {
  const out: string[] = []
  if (!s.billing?.entityId) out.push('请选择合作主体')
  if (!s.billing?.accountId) out.push('请选择收款账号')
  if (!s.tenant) out.push('请选择客户')
  else if (s.tenant.blacklist_flag) out.push('黑名单客户不得新建合同')
  else if (['未查', '拒绝'].includes(s.tenant.kyc_status)) out.push('客户准入未通过')
  if (!s.units.length) out.push('请选择房号')
  for (const f of ALL_DATE_FIELDS) {
    const v = (s.dates[f.key] ?? '').trim()
    if (f.required && !v) out.push(`请填写${f.label.split('（')[0]}`)
    else if (v && !isDate(v)) out.push(`${f.label.split('（')[0]}格式须为 YYYY-MM-DD`)
  }
  if (!(s.quarterly > 0)) out.push('请填写季度租金')
  if ((s.propertyUnitPrice ?? 0) < 0) out.push('物业单价不得为负数')
  if (s.propertyArea !== null && s.propertyArea !== undefined && !(s.propertyArea > 0)) out.push('物业计算面积须大于 0')
  return out
}

export function buildPayload(s: WizardState): Any {
  const p: Any = {
    entity_id: s.billing?.entityId ?? null,
    account_id: s.billing?.accountId ?? null,
    // 不开票时适用税率固定 0%（不生成税金账单），不提交所选税率字典
    tax_rate_id: s.billing?.needInvoice ? (s.billing?.taxRateId ?? null) : null,
    need_invoice: !!s.billing?.needInvoice,
    tenant_id: s.tenant?.tenant_id, units: s.units, escalation_rate: s.escalationPct / 100,
    escalation_base: s.escalationBase,
    rent_concessions: s.chips.map((i) => CONCESSION_OPTIONS[Number(i)]?.c).filter(Boolean),
    quarterly_rent: s.quarterly, monthly_rent: +(s.quarterly / 3).toFixed(2),
    prop_unit_price: s.propertyUnitPrice, prop_area: propertyArea(s), prop_price_month: propertyMonthly(s),
    rent_free_mode: s.freeMode,
    pay_terms: s.payTerms || '押三付三',
    deposit_months: s.depositMonths ?? 3,
  }
  for (const f of ALL_DATE_FIELDS) if (s.dates[f.key]) p[f.key] = s.dates[f.key]
  return p
}
