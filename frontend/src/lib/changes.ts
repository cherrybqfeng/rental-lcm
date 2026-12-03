// 变更单：类型表单规格、前后对照文案、状态标签（纯函数）
import type { Any, Field } from './forms'
import { fmtMoney } from './format'

export const CHANGE_TYPES = ['租金', '租期', '付款', '用途', '面积', '主体'] as const
export const CHANGE_HELP: Record<string, string> = {
  租金: '新月租金自生效日起适用；生效日之后、未核销的期次按新租金重算，已核销期次不改。',
  租期: '延长：追加期次；缩短：作废多余的未核销期次。新到期日之后已有核销则不允许缩短。',
  付款: '生效日之后、未核销的期次按新付款方式重排；生效日之后已有核销则不允许。',
  面积: '新面积自生效日起适用；生效日之后、未核销的期次按新面积重算，月租金按日单价同步调整，主房号计租面积随增减。已核销期次不改。',
  主体: '变更合同承租人（如股权转让 / 更名）；账单与收款历史保持不变，不重算金额。新承租人不得在黑名单中。',
  用途: '仅记录变更后的备注 / 用途说明，不改计费。',
}

/** 各类型的专属字段（生效日、补充协议编号、说明另行追加） */
export function typeFields(type: string, contract: Any, tenants: { value: string; label: string }[] = []): Field[] {
  if (type === '租金') {
    return [
      { key: 'monthly_rent', label: '新月租金（元）', type: 'number', required: true, min: 0, value: String(contract.monthly_rent ?? '') },
      { key: 'escalation_rate', label: '新递增率（小数，可空，如 0.05）', type: 'number', min: 0, placeholder: `现为 ${contract.escalation ?? 0}` },
    ]
  }
  if (type === '面积') return [{ key: 'area', label: '新面积（㎡）', type: 'number', required: true, min: 0, value: String(contract.area ?? '') }]
  if (type === '主体') return [{ key: 'tenant_id', label: '变更后的承租人', type: 'select', required: true, options: tenants.filter((t) => t.value !== contract.tenant_id) }]
  if (type === '租期') return [{ key: 'end_date', label: '新到期日', type: 'date', required: true, value: contract.end_date }]
  if (type === '付款') return [{ key: 'pay_terms', label: '新付款方式', required: true, value: contract.pay_terms, placeholder: '如 押三付一' }]
  return [{ key: 'remark', label: '变更后的备注 / 用途说明', type: 'textarea', required: true, full: true, maxLength: 300, value: contract.remark ?? '' }]
}

export const AFTER_KEYS: Record<string, string[]> = { 租金: ['monthly_rent', 'escalation_rate'], 租期: ['end_date'], 付款: ['pay_terms'], 用途: ['remark'], 面积: ['area'], 主体: ['tenant_id'] }

const LABEL: Record<string, string> = { monthly_rent: '月租金', price_day: '日单价', escalation_rate: '递增率', end_date: '到期日', pay_terms: '付款方式', remark: '备注', area: '面积', tenant: '承租人' }
const fmtVal = (k: string, v: unknown): string => {
  if (v === null || v === undefined || v === '') return '—'
  if (k === 'monthly_rent') return fmtMoney(Number(v))
  if (k === 'area') return `${Number(v)} ㎡`
  if (k === 'price_day') return `¥${Number(v).toFixed(4)}`
  if (k === 'escalation_rate') return `${+(Number(v) * 100).toFixed(2)}%`
  return String(v)
}

/** 前后对照：`月租金 ¥12,775.00 → ¥9,000.00` 的行列表 */
export function baLines(ba: Record<string, { before: unknown; after: unknown }> | null | undefined): string[] {
  return Object.entries(ba ?? {}).filter(([k]) => k !== 'tenant_id').map(([k, v]) => `${LABEL[k] ?? k}：${fmtVal(k, v.before)} → ${fmtVal(k, v.after)}`)
}

export const CHANGE_STATUS: Record<string, [string, string]> = {
  draft: ['待审批', 'b-warn'], approved: ['已批准·待生效', 'b-info'], effective: ['已生效', 'b-ok'], rejected: ['已驳回', 'b-gray'],
}

export function afterPayload(type: string, v: Any): Any {
  const out: Any = {}
  for (const k of AFTER_KEYS[type] ?? []) {
    const x = String(v[k] ?? '').trim()
    if (x !== '') out[k] = k === 'monthly_rent' || k === 'escalation_rate' || k === 'area' ? Number(x) : x
  }
  return out
}
