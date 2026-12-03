// 退租办理动作：发起 / 费用测算 / 押金结算 / 完成当前步 / 完结 / 取消，全部走真实接口，由服务端执行八步顺序与闸门。
// 原型里的「提交并流转」「取消退租」「＋ 发起退租」演示按钮改接真实动作；动作条用现有 .btn 样式插在场景 chips 下方。
import { api, ApiError, token } from '../api/client'
import { fmtMoney } from './contracts'
import { REASON } from './exits'
import type { FormSpec } from './form'
import { todayLocal } from './dates'

type Any = Record<string, any>
const STEPS = ['受理立案', '费用测算', '协商签署', '现场验收', '费用结清', '押金处理', '房屋交还', '归档释放']

export interface ExitDeps {
  form: (spec: FormSpec) => Promise<Any | null>
  /** 可发起退租的合同（在租 / 已到期），用于下拉；为空则退化为手填合同号 */
  contracts: () => Any[]
  confirm: (msg: string) => boolean
  notify: (msg: string) => void
  reload: () => Promise<void>
}

export function settlementText(r: Any): string {
  return `押金 ${fmtMoney(r.deposit)}；应扣 ${fmtMoney(r.total_deduct)}（欠租 ${fmtMoney(r.arrears)} · 违约金 ${fmtMoney(r.penalty)} · 追回 ${fmtMoney(r.concession_clawback)} · 占用费 ${fmtMoney(r.occupation_fee)} · 水电 ${fmtMoney(r.utilities)}）→ ${r.direction} ${fmtMoney(Math.abs(r.balance))}`
}

export function bindExitActions(root: ParentNode, d: ExitDeps) {
  const sc = root.querySelector('#sc-exit')
  if (!sc) return { setCurrent: (_e: Any | null) => {}, start: async () => {} }
  let cur: Any | null = null

  const run = async (fn: () => Promise<string | void>) => {
    try {
      const msg = await fn()
      await d.reload()
      if (msg) d.notify(msg)
    } catch (e) {
      d.notify(e instanceof ApiError ? e.message : '网络错误，请稍后重试')
      await d.reload().catch(() => {}) // 失败多因状态已变（如他人已完成该步）：刷新到最新
    }
  }
  const need = (): Any | null => { if (!token.get()) { d.notify('请先登录'); return null } if (!cur) d.notify('没有选中的进行中退租单'); return cur }
  const today = () => todayLocal()
  const completeStep = async () => {
    const e = need(); if (!e) return
    const n = Math.min(Math.max(e.step ?? 1, 1), 8)
    if (!d.confirm(`确认完成 ${e.no} 第 ${n} 步「${STEPS[n - 1]}」？完成后不可回退。`)) return
    await run(async () => { await api(`/exits/${encodeURIComponent(e.no)}/steps/${n}/complete`, { method: 'POST', body: {} }); return `第 ${n} 步「${STEPS[n - 1]}」已完成` })
  }
  const cancel = async () => {
    const e = need(); if (!e) return
    const v = await d.form({ title: `取消退租 ${e.no}`, sub: `合同将回到「${e.prev_lc ?? '原状态'}」，房源恢复在租`, submit: '确认取消退租', danger: true,
      fields: [{ key: 'reason', label: '取消原因', required: true, full: true, placeholder: '如：客户决定续租' }] })
    if (!v) return
    await run(async () => { await api(`/exits/${encodeURIComponent(e.no)}/cancel`, { method: 'POST', body: { reason: v.reason } }); return `${e.no} 已取消` })
  }
  const settle = async () => {
    const e = need(); if (!e) return
    const v = await d.form({ title: `费用测算 ${e.no}`, sub: '只测算不保存', submit: '测算', fields: [
      { key: 'acceptance_date', label: '验收完成日', type: 'date', required: true, value: today() },
      { key: 'utilities', label: '水电等待结算费用（元）', type: 'number', min: 0, value: '0' },
      { key: 'overdue_days', label: '逾期未交还天数', type: 'number', min: 0, value: '0' },
    ] })
    if (!v) return
    try {
      const r = await api(`/exits/${encodeURIComponent(e.no)}/settlement`, { method: 'POST',
        body: { utilities: Number(v.utilities) || 0, overdue_days: Math.trunc(Number(v.overdue_days)) || 0, acceptance_date: v.acceptance_date } })
      d.notify(settlementText(r) + (r.refund_due_date ? `；退还截止 ${r.refund_due_date}` : ''))
    } catch (err) { d.notify(err instanceof ApiError ? err.message : '网络错误，请稍后重试') }
  }
  const deposit = async () => {
    const e = need(); if (!e) return
    const v = await d.form({ title: `押金结算 ${e.no}`, sub: '扣项须逐项有依据（账单号 / 照片编号）', submit: '确认结算', fields: [
      { key: 'acceptance_date', label: '验收完成日', type: 'date', required: true, value: today() },
    ], rows: { key: 'deduct_items', title: '押金扣项（可不填）', requiredWhenUsed: ['item', 'amount', 'basis'], hint: '每一行的「项目、金额、依据」须填全；没有扣项则留空。', columns: [
      { key: 'item', label: '项目', placeholder: '如 清洁费' },
      { key: 'amount', label: '金额（元）', type: 'number', min: 0 },
      { key: 'basis', label: '依据', placeholder: '账单号 / 照片编号' },
    ] } })
    if (!v) return
    const items = (v.deduct_items as Any[]).map((r) => ({ item: r.item, amount: Number(r.amount), basis: r.basis }))
    await run(async () => { await api(`/exits/${encodeURIComponent(e.no)}/deposit-settlement`, { method: 'POST', body: { acceptance_date: v.acceptance_date, deduct_items: items } }); return `押金已结算（扣项 ${items.length} 项）` })
  }
  const close = async () => {
    const e = need(); if (!e) return
    if (!d.confirm(`确认完结 ${e.no}？合同将置为已终止，房源释放为空置，不可撤销。`)) return
    await run(async () => { await api(`/exits/${encodeURIComponent(e.no)}/close`, { method: 'POST', body: {} }); return `${e.no} 已完结，房源已释放` })
  }
  const start = async () => {
    if (!token.get()) return d.notify('请先登录')
    const list = d.contracts()
    const first = list[0]
    const v = await d.form({ title: '发起退租', sub: '系统校验合同状态与八步闸门', submit: '发起退租', fields: [
      list.length
        ? { key: 'contract_id', label: '合同', type: 'select', required: true, value: first.contract_no, full: true,
            options: list.map((c) => ({ value: c.contract_no, label: `${c.contract_no} · ${c.tenant} · ${c.unit_summary}（${c.lc === 'expired' ? '已到期' : '在租'}）` })) }
        : { key: 'contract_id', label: '合同号', required: true, full: true, placeholder: '须为在租 / 已到期状态的合同' },
      { key: 'reason', label: '退租类型', type: 'select', required: true, value: first?.lc === 'expired' ? 'expiry' : 'early',
        options: [{ value: 'early', label: '提前退租' }, { value: 'expiry', label: '到期退租' }, { value: 'breach', label: '违约清退' }] },
      { key: 'planned_exit_date', label: '计划退租日', type: 'date', required: true, value: today() },
    ] })
    if (!v) return
    await run(async () => {
      const r = await api('/exits', { method: 'POST', body: { contract_id: v.contract_id, reason: v.reason, planned_exit_date: v.planned_exit_date } })
      return `已发起 ${r.no}（${REASON[v.reason]}）`
    })
  }

  // 动作条（现有 .btn 样式，插在场景 chips 之后）
  let bar = sc.querySelector<HTMLElement>('#exitActions')
  if (!bar) {
    bar = document.createElement('div')
    bar.id = 'exitActions'
    bar.setAttribute('style', 'display:none;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:14px')
    sc.querySelector('#exitChips')?.after(bar)
  }
  const mk = (id: string, text: string, cls: string, fn: () => void) => {
    const b = document.createElement('button')
    b.id = id
    b.className = `btn ${cls} btn-s`
    b.textContent = text
    b.addEventListener('click', fn)
    return b
  }
  const bStep = mk('exitDoStep', '', 'btn-p', completeStep)
  bar.replaceChildren(bStep, mk('exitSettle', '费用测算', 'btn-o', settle), mk('exitDeposit', '押金结算', 'btn-o', deposit),
    mk('exitClose', '完结退租', 'btn-o', close), mk('exitCancel', '取消退租', 'btn-o', cancel))

  const setCurrent = (e: Any | null) => {
    cur = e
    bar!.style.display = e ? 'flex' : 'none'
    if (e) { const n = Math.min(Math.max(e.step ?? 1, 1), 8); const all = (e.done ?? []).includes(8); bStep.textContent = all ? '八步已全部完成' : `完成第 ${n} 步「${STEPS[n - 1]}」`; bStep.disabled = all }
  }

  // 原型里的演示按钮改接真实动作
  const rebind = (btn: HTMLElement, fn: () => void) => { btn.removeAttribute('onclick'); btn.addEventListener('click', fn) }
  sc.querySelectorAll<HTMLElement>('#exitPanes button').forEach((b) => {
    const t = b.textContent ?? ''
    if (t.startsWith('提交并流转')) rebind(b, completeStep)
    else if (t === '取消退租') rebind(b, cancel)
  })
  const startBtn = sc.querySelector<HTMLElement>('.pagehead .acts .btn-p')
  if (startBtn) rebind(startBtn, start)
  return { setCurrent, start }
}
