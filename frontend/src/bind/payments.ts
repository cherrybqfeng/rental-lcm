// 登记收款：把原型的「登记收款」弹层接到真实核销接口（POST /receivables/{bill_no}/write-off）。
// 弹层 DOM 不动，只改写其内容；覆盖原型的全局 openPay / payAlloc / savePay（弹层里的内联 onclick 调的就是它们）。
import { api, ApiError } from '../api/client'
import { fmtMoney } from './contracts'
import { todayLocal } from './dates'

type Any = Record<string, any>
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

/** 按到期日先后依次分配；返回每张被选账单的分配额（已核销账单不可选） */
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

const $ = (id: string) => document.getElementById(id) as HTMLInputElement
const el = <K extends keyof HTMLElementTagNameMap>(tag: K, cls?: string, text?: string, style?: string) => {
  const e = document.createElement(tag)
  if (cls) e.className = cls
  if (text !== undefined) e.textContent = text
  if (style) e.setAttribute('style', style)
  return e
}

export function billCard(b: PayBill, checked: boolean): HTMLElement {
  const card = el('div', 'bill')
  card.dataset.bill = b.bill_no
  card.dataset.amt = String(b.outstanding)
  card.dataset.due = b.due_date
  const label = document.createElement('label')
  const cb = document.createElement('input')
  cb.type = 'checkbox'
  cb.checked = checked
  label.append(cb, el('span', 'mono', b.contract_id), document.createTextNode(` ${b.tenant} · ${b.cat} ${b.period_from ?? b.due_date}`))
  const bm = el('div', 'bm')
  bm.append(document.createTextNode(`应收 ${fmtMoney(b.amount)} · 未收 ${fmtMoney(b.outstanding)} · `))
  if (b.bill_status === 'overdue') bm.append(el('span', undefined, `逾期 ${b.overdue_days} 天`, 'color:var(--bad)'))
  else if (b.bill_status === 'partial') bm.append(document.createTextNode('部分核销'))
  else bm.append(document.createTextNode('待收'))
  card.append(label, bm)
  return card
}

export interface PayApi {
  open: (billNo?: string) => void
  setBills: (bills: PayBill[]) => void
}

/** onSaved：保存成功后刷新台账；notify：提示条 */
export function bindPayments(onSaved: () => Promise<void>, notify: (m: string) => void): PayApi {
  let bills: PayBill[] = []
  let idem: Record<string, string> = {}
  const selected = new Set<string>() // 勾选状态独立于列表 DOM：搜索过滤、重绘都不丢
  const open_ = () => $('payModal') as unknown as HTMLElement

  const pending = () => bills.filter((b) => b.outstanding > 0)
  const renderList = (preselect?: string, filter = '') => {
    const left = document.getElementById('payLeft')!
    const box = left.querySelector('.billbox')!
    const f = filter.trim().toLowerCase()
    if (preselect) selected.add(preselect)
    const list = pending().filter((b) => !f || `${b.contract_id} ${b.tenant}`.toLowerCase().includes(f))
    box.replaceChildren(...(list.length ? list.map((b) => billCard(b, selected.has(b.bill_no)))
      : [el('div', undefined, '没有待核销的账单', 'text-align:center;color:#8a96ad;padding:14px')]))
    alloc()
  }

  const picked = (): PayBill[] => {
    return pending().filter((b) => selected.has(b.bill_no))
  }

  const alloc = () => {
    const v = parseAmount($('payAmount').value)
    document.querySelectorAll<HTMLElement>('#payLeft .bill').forEach((b) => b.classList.toggle('sel', !!b.querySelector<HTMLInputElement>('input')?.checked))
    const rows = allocate(v, picked()).map((a) => {
      const tr = el('tr')
      const st = el('td')
      const full = a.amount >= a.bill.outstanding - 0.004
      st.append(el('span', `badge ${full ? 'b-ok' : a.amount > 0 ? 'b-warn' : 'b-gray'}`, full ? '已核销' : a.amount > 0 ? '部分核销' : '未分配'))
      tr.append(el('td', 'mono', `${a.bill.contract_id} ${a.bill.cat} ${a.bill.period_from ?? a.bill.due_date}`), el('td', 'num', fmtMoney(a.bill.outstanding)),
        el('td', 'num', fmtMoney(a.amount), 'color:var(--ok)'), st)
      return tr
    })
    const empty = el('tr'); const td = el('td', undefined, '未选择账单', 'text-align:center;color:#8a96ad'); td.colSpan = 4; empty.append(td)
    document.getElementById('payAllocBody')!.replaceChildren(...(rows.length ? rows : [empty]))
  }

  const open = (billNo?: string) => {
    if (!bills.length) return notify('台账尚未加载，请先登录')
    document.getElementById('payTitle')!.textContent = '登记收款'
    document.getElementById('paySub')!.textContent = '登记到账金额并核销对应应收账单 · 一笔记账可拆多笔核销'
    $('payDate').value = todayLocal()
    const b = billNo ? bills.find((x) => x.bill_no === billNo) : undefined
    $('payAmount').value = b ? b.outstanding.toFixed(2) : ''
    $('payVoucher').value = ''
    $('payRemark').value = ''
    $('payCheck').value = ''
    idem = {}
    selected.clear()
    renderList(billNo)
    const search = document.querySelector<HTMLInputElement>('#payLeft input.inp')
    if (search) { search.value = ''; search.oninput = () => renderList(undefined, search.value) }
    document.getElementById('payLeft')!.onchange = (e) => {
      const card = (e.target as HTMLElement).closest<HTMLElement>('.bill')
      const no = card?.dataset.bill
      if (no) (card!.querySelector<HTMLInputElement>('input')!.checked ? selected.add(no) : selected.delete(no))
      alloc()
    }
    document.getElementById('payFootTip')!.textContent = '保存后台账口径同步刷新；核销写入 receipt 与 audit_log'
    open_().classList.add('on')
  }

  const save = async (more: boolean) => {
    const amount = parseAmount($('payAmount').value)
    const sel = picked()
    const err = validatePay(amount, sel)
    if (err) return notify(err)
    if (!$('payDate').value || !/^\d{4}-\d{2}-\d{2}$/.test($('payDate').value)) return notify('收款日期格式须为 YYYY-MM-DD')
    if ($('payMethod').value === '支票' && !$('payCheck').value.trim()) return notify('支票方式须填写票据号码')
    const note = [`方式：${$('payMethod').value}`, `账户：${$('payAccount').value}`, $('payCheck').value && `票据：${$('payCheck').value}`, $('payRemark').value]
      .filter(Boolean).join('；')
    const plan = allocate(amount, sel).filter((a) => a.amount > 0)
    let done = 0
    try {
      for (const a of plan) {
        idem[a.bill.bill_no] ||= globalThis.crypto?.randomUUID?.() ?? `${Date.now()}-${a.bill.bill_no}`
        await api(`/receivables/${encodeURIComponent(a.bill.bill_no)}/write-off`, {
          method: 'POST', headers: { 'Idempotency-Key': idem[a.bill.bill_no] },
          body: { amount: a.amount, paid_date: $('payDate').value, voucher_no: $('payVoucher').value.trim(), remark: note },
        })
        done++
      }
    } catch (e) {
      await onSaved().catch(() => {})
      const msg = e instanceof ApiError ? e.message : '网络错误，请稍后重试'
      return notify(done ? `已核销 ${done}/${plan.length} 张后失败：${msg}（可检查后重试，已成功的不会重复）` : msg)
    }
    await onSaved().catch(() => {})
    notify(`✓ 已登记 ${fmtMoney(amount)}，核销 ${plan.length} 张账单`)
    if (more) {
      $('payAmount').value = ''; $('payVoucher').value = ''; $('payRemark').value = ''; idem = {}
      selected.clear()
      renderList()
    } else open_().classList.remove('on')
  }

  const w = window as Any
  w.openPay = (a?: unknown) => open(typeof a === 'string' ? a : undefined)
  w.payAlloc = alloc
  w.savePay = (more: boolean) => void save(!!more)
  return { open, setBills: (b) => { bills = b } }
}
