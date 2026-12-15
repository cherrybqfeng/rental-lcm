// 单笔核销：把「全额核销 / 部分核销」合并为一个「核销」动作。
// 弹窗预填未收余额（默认为全额核销），金额可改小作部分核销；强校验 0 < 金额 ≤ 未收余额。
import { api } from '../api/client'
import { formAction } from '../stores/dialog'
import { fmtMoney, todayLocal } from './format'
import { toast } from '../stores/dialog'
import type { Any } from './forms'

export interface WriteOffConfig {
  /** 弹窗标题里的对象标识（合同号 / 计提单号） */
  ref: string
  /** 该笔账款的未收（未核销）余额 */
  outstanding: number
  /** 核销接口路径 */
  endpoint: string
  /** 补充展示信息（科目、期间等） */
  detail?: string
  /** 日期字段标签，默认「收款日期」 */
  dateLabel?: string
  /** 凭证字段 key（应收 voucher_no / 应付 voucher），默认 voucher_no */
  voucherKey?: string
  /** 凭证字段标签 */
  voucherLabel?: string
}

export async function writeOffBill(cfg: WriteOffConfig): Promise<boolean> {
  const cap = Math.round(cfg.outstanding * 100) / 100
  const vKey = cfg.voucherKey ?? 'voucher_no'
  let used = 0
  const ok = await formAction({
    title: `核销 · ${cfg.ref}`,
    titleNoWrap: true,
    sub: `${cfg.detail ? `${cfg.detail}　｜　` : ''}未收 ${fmtMoney(cap)}　｜　默认全额核销；如需部分核销请改小金额（须大于 0 且不超过未收余额）`,
    submit: '确认核销',
    fields: [
      { key: 'amount', label: `本次核销金额（元，不含税，≤ ${fmtMoney(cap)}）`, type: 'number', required: true,
        min: 0.01, max: cap, value: cap.toFixed(2), full: true },
      { key: 'paid_date', label: cfg.dateLabel ?? '收款日期', type: 'date', required: true, value: todayLocal(), full: true },
      { key: vKey, label: cfg.voucherLabel ?? '银行流水号 / 凭证号', placeholder: '选填', full: true },
      { key: 'remark', label: '备注', type: 'textarea', placeholder: '选填', full: true },
    ],
  }, (v: Any) => {
    used = Number(v.amount)
    return api(cfg.endpoint, {
      method: 'POST',
      body: { amount: used, paid_date: v.paid_date, [vKey]: v[vKey] ?? '', remark: v.remark ?? '' },
    })
  })
  if (ok) toast(`已核销 ${fmtMoney(used)}`)
  return !!ok
}
