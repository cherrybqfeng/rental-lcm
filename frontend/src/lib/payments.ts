// 登记收款：金额解析、按到期日先后分配、校验（纯函数，以分为单位避免浮点误差）
import { fmtMoney } from './format'

export interface PayBill {
  bill_no: string
  contract_id: string
  tenant: string
  cat: string
  due_date: string
  amount: number
  received: number
  outstanding: number
  bill_status: string
  overdue_days: number
  period_from?: string
}
export interface Allocation { bill: PayBill; amount: number }

export function allocate(total: number, bills: PayBill[]): Allocation[] {
  let left = Math.round(total * 100)
  return [...bills].sort((a, b) => a.due_date.localeCompare(b.due_date)).map((bill) => {
    const need = Math.round(bill.outstanding * 100)
    const a = Math.max(Math.min(left, need), 0)
    left -= a
    return { bill, amount: a / 100 }
  })
}

export function parseAmount(s: string): number {
  const v = parseFloat((s || '').replace(/[,¥\s]/g, ''))
  return Number.isFinite(v) ? Math.round(v * 100) / 100 : 0
}

export function validatePay(amount: number, picked: PayBill[]): string | null {
  if (!picked.length) return '请选择要核销的账单'
  if (!(amount > 0)) return '请填写收款金额'
  const cap = Math.round(picked.reduce((a, b) => a + b.outstanding, 0) * 100) / 100
  if (amount > cap) return `收款金额超过所选账单未收合计（${fmtMoney(cap)}）`
  return null
}

/** 全额 / 部分核销模式校验：全额必须覆盖全部未收，部分必须小于全部未收。 */
export function validateWriteOff(amount: number, picked: PayBill[], mode: 'full' | 'partial'): string | null {
  const base = validatePay(amount, picked)
  if (base) return base
  const cap = Math.round(picked.reduce((a, b) => a + b.outstanding, 0) * 100) / 100
  if (mode === 'full' && Math.abs(amount - cap) > 0.004) {
    return `全额核销金额须等于所选账单未收合计（${fmtMoney(cap)}）`
  }
  if (mode === 'partial' && cap - amount <= 0.004) {
    return `部分核销金额须小于未收合计（${fmtMoney(cap)}）`
  }
  return null
}
