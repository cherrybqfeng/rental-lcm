// 退租办理动作：发起 / 费用测算 / 押金结算 / 完成当前步 / 完结 / 取消，全部走真实接口，由服务端执行八步顺序与闸门。
// 原型里的「提交并流转」「取消退租」「＋ 发起退租」演示按钮改接真实动作；动作条用现有 .btn 样式插在场景 chips 下方。
import { api, ApiError, token } from '../api/client'
import { fmtMoney } from './contracts'
import { REASON } from './exits'

type Any = Record<string, any>
const STEPS = ['受理立案', '费用测算', '协商签署', '现场验收', '费用结清', '押金处理', '房屋交还', '归档释放']
const REASON_BY_LABEL: Record<string, string> = { 提前退租: 'early', 到期退租: 'expiry', 违约清退: 'breach', early: 'early', expiry: 'expiry', breach: 'breach' }
const DATE_RE = /^\d{4}-\d{2}-\d{2}$/

export interface ExitDeps {
  prompt: (msg: string, def?: string) => string | null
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
  const today = () => new Date().toISOString().slice(0, 10)
  const askDate = (msg: string, def: string): string | null => {
    const v = d.prompt(msg, def)
    if (v === null) return null
    if (!DATE_RE.test(v.trim())) { d.notify('日期格式须为 YYYY-MM-DD'); return null }
    return v.trim()
  }

  const completeStep = async () => {
    const e = need(); if (!e) return
    const n = Math.min(Math.max(e.step ?? 1, 1), 8)
    if (!d.confirm(`确认完成 ${e.no} 第 ${n} 步「${STEPS[n - 1]}」？完成后不可回退。`)) return
    await run(async () => { await api(`/exits/${encodeURIComponent(e.no)}/steps/${n}/complete`, { method: 'POST', body: {} }); return `第 ${n} 步「${STEPS[n - 1]}」已完成` })
  }
  const cancel = async () => {
    const e = need(); if (!e) return
    const why = d.prompt('取消退租须填写原因：')
    if (why === null) return
    if (!why.trim()) return d.notify('取消退租须填写原因')
    if (!d.confirm(`确认取消 ${e.no}？合同将回到「${e.prev_lc ?? '原状态'}」。`)) return
    await run(async () => { await api(`/exits/${encodeURIComponent(e.no)}/cancel`, { method: 'POST', body: { reason: why.trim() } }); return `${e.no} 已取消` })
  }
  const settle = async () => {
    const e = need(); if (!e) return
    const ut = d.prompt('水电等待结算费用（元，没有填 0）：', '0')
    if (ut === null) return
    const od = d.prompt('逾期未交还天数（没有填 0）：', '0')
    if (od === null) return
    const ad = askDate('验收完成日（用于押金退还时限）：', today())
    if (!ad) return
    try {
      const r = await api(`/exits/${encodeURIComponent(e.no)}/settlement`, { method: 'POST', body: { utilities: Number(ut) || 0, overdue_days: Number(od) || 0, acceptance_date: ad } })
      d.notify(settlementText(r) + (r.refund_due_date ? `；退还截止 ${r.refund_due_date}` : ''))
    } catch (err) { d.notify(err instanceof ApiError ? err.message : '网络错误，请稍后重试') }
  }
  const deposit = async () => {
    const e = need(); if (!e) return
    const ad = askDate('验收完成日：', today())
    if (!ad) return
    if (!d.confirm('确认押金结算？（此处不录入扣项；扣项须逐项附依据，另行录入）')) return
    await run(async () => { await api(`/exits/${encodeURIComponent(e.no)}/deposit-settlement`, { method: 'POST', body: { acceptance_date: ad, deduct_items: [] } }); return '押金已结算' })
  }
  const close = async () => {
    const e = need(); if (!e) return
    if (!d.confirm(`确认完结 ${e.no}？合同将置为已终止，房源释放为空置，不可撤销。`)) return
    await run(async () => { await api(`/exits/${encodeURIComponent(e.no)}/close`, { method: 'POST', body: {} }); return `${e.no} 已完结，房源已释放` })
  }
  const start = async () => {
    if (!token.get()) return d.notify('请先登录')
    const no = d.prompt('合同号（须为在租 / 已到期状态）：')
    if (!no || !no.trim()) return
    const label = d.prompt('退租类型：提前退租 / 到期退租 / 违约清退', '到期退租')
    const reason = label ? REASON_BY_LABEL[label.trim()] : undefined
    if (!reason) return label === null ? undefined : d.notify('退租类型须为：提前退租 / 到期退租 / 违约清退')
    const date = askDate('计划退租日：', today())
    if (!date) return
    await run(async () => {
      const r = await api('/exits', { method: 'POST', body: { contract_id: no.trim(), reason, planned_exit_date: date } })
      return `已发起 ${r.no}（${REASON[reason]}）`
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
