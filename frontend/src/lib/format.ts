// 通用格式化与标签映射（纯函数，无 DOM）
export const dash = (v: unknown): string => (v === null || v === undefined || v === '' ? '—' : String(v))

export const fmtArea = (n: number | null | undefined) =>
  (n ?? 0).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
export const fmtMoney = (n: number | null | undefined) => ((n ?? 0) < 0 ? '-¥' : '¥') + fmtArea(Math.abs(n ?? 0))
export const fmtYuan = (n: number | null | undefined) => '¥' + Math.round(n ?? 0).toLocaleString('en-US')
export const fmtPct = (r: number | null | undefined, d = 1) => (r == null ? '—' : `${(r * 100).toFixed(d)}%`)

/** 本地日历日期 YYYY-MM-DD（不能用 toISOString：那是 UTC，东八区凌晨会差一天） */
export function todayLocal(d: Date = new Date()): string {
  const p = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`
}

export const LC: Record<string, [string, string]> = {
  draft: ['草稿', 'b-gray'], pending_sign: ['待签约', 'b-info'], signed: ['已签约', 'b-info'], leasing: ['在租', 'b-ok'],
  amended: ['在租（已变更）', 'b-ok'], expired: ['已到期', 'b-warn'], vacating: ['退租中', 'b-warn'], terminated: ['已终止', 'b-gray'],
}
export const lcLabel = (lc: string): [string, string] => LC[lc] ?? [lc, 'b-gray']

/** 合同可手动流转到的下一状态（退租 / 终止由退租单流程驱动，不在此列） */
export const NEXT_LC: Record<string, { to: string; label: string }[]> = {
  draft: [{ to: 'pending_sign', label: '提交送审' }],
  pending_sign: [{ to: 'signed', label: '确认签署' }],
  signed: [{ to: 'leasing', label: '起租生效' }],
  leasing: [{ to: 'expired', label: '标记已到期' }],
}

export function billStatus(b: Record<string, any>): [string, string] {
  return b.bill_status === 'paid' ? ['已核销', 'b-ok']
    : b.bill_status === 'partial' ? ['部分核销', 'b-warn']
    : b.bill_status === 'overdue' ? [`逾期 ${b.overdue_days} 天`, 'b-bad']
    : ['待核销', 'b-info']
}

/** 常用收款科目（与后端 apps/lcm/constants.py CATS 保持一致） */
export const CATS: string[] = ['房租', '物业费', '押金', '水电费', '税金', '风口费', '其他']

export const REASON: Record<string, string> = { early: '提前退租', expiry: '到期退租', breach: '违约清退' }
export const EXIT_STEPS = ['受理立案', '费用测算', '协商签署', '现场验收', '费用结清', '押金处理', '房屋交还', '归档释放']
export const EXIT_STEP_HELP: string[] = [
  '提交退租申请单，系统校验合同状态并锁定房源（退租中不可预订 / 拆分）。',
  '测算欠租、违约金、优惠追回、占用费与水电，得出押金应退 / 应补缴。可随时点「费用测算」查看。',
  '与承租方协商并签署退租协议，明确交还日与费用。',
  '现场验收：对照交付标准逐项核定，登记验收完成日（押金退还时限从此日起算）。',
  '结清水电物业等费用，抄表结算到交还日。',
  '押金结算：须先登记验收完成日及押金扣项（逐项附依据），完成后才可办理本步。',
  '回收钥匙 / 门禁 / 车位，处置遗留物品。',
  '八步全部完成并押金已结算后，点「完结退租」：合同置为已终止，房源释放为空置。',
]

export function settlementText(r: Record<string, number | string>): string {
  const m = (k: string) => fmtMoney(Number(r[k]))
  return `押金 ${m('deposit')}；应扣 ${m('total_deduct')}（欠租 ${m('arrears')} · 违约金 ${m('penalty')} · 追回 ${m('concession_clawback')} · 占用费 ${m('occupation_fee')} · 水电 ${m('utilities')}）→ ${r.direction} ${fmtMoney(Math.abs(Number(r.balance)))}`
}
