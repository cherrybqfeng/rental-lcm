// 小程序画面（手机预览）：首页待办与经营摘要、合同详情三口径与逐期记录；数据来自 /mp/* 接口（不含 NER / 让利率）。
import { fmtMoney } from './contracts'
import { billStatus } from './ledger'

type Any = Record<string, any>

const el = <K extends keyof HTMLElementTagNameMap>(tag: K, cls?: string, text?: string, style?: string) => {
  const e = document.createElement(tag)
  if (cls) e.className = cls
  if (text !== undefined) e.textContent = text
  if (style) e.setAttribute('style', style)
  return e
}
const catClass = (c: string) => (/逾期|催/.test(c) ? 'b-bad' : /到期|退/.test(c) ? 'b-warn' : 'b-info')
const yuan = (n: number) => '¥' + Math.round(n).toLocaleString('en-US')

export function renderMpHome(root: ParentNode, home: Any, user: Any | null) {
  const sc = root.querySelector('#sc-mp-home')
  const body = sc?.querySelector('.phone .body')
  if (!sc || !body) return
  const s = home.summary ?? {}
  const banner = body.children[1] as HTMLElement | undefined // 结构定位：问候横幅（避免依赖行内样式文本）
  if (banner && banner.children.length >= 2) {
    banner.children[0].textContent = `你好，${user?.name ?? ''}`
    banner.children[1].textContent = `本月应收 ${yuan(s.month_amount ?? 0)} · 未收 ${yuan(s.month_outstanding ?? 0)}`
  }
  const hs = Array.from(body.querySelectorAll('.mp-h'))
  const todoH = hs.find((h) => h.textContent?.startsWith('待办提醒'))
  const sumH = hs.find((h) => h.textContent === '经营摘要')
  if (todoH) {
    todoH.textContent = `待办提醒（${home.todos.length}）`
    let n = todoH.nextElementSibling
    while (n && n.classList.contains('mp-card')) { const next = n.nextElementSibling; n.remove(); n = next }
    let anchor: Element = todoH
    for (const t of home.todos as Any[]) {
      const card = el('div', 'mp-card')
      const head = el('div', undefined, undefined, 'display:flex;gap:6px;align-items:center')
      head.append(el('span', `badge ${catClass(t.category)}`, t.category))
      card.append(head, el('div', undefined, t.title, 'font-size:11.5px;margin-top:5px'))
      anchor.after(card)
      anchor = card
    }
    if (!home.todos.length) todoH.after(el('div', 'mp-card', '暂无待办', 'font-size:11.5px;color:#8a96ad'))
  }
  const sum = sumH?.nextElementSibling
  if (sum) {
    sum.replaceChildren(document.createTextNode(`在租合同 ${s.active_contracts ?? 0} ｜ 在租面积 ${Math.round(s.leased_area ?? 0).toLocaleString('en-US')} ㎡`),
      document.createElement('br'), document.createTextNode(`本月应收 ${yuan(s.month_amount ?? 0)} · 未收 ${yuan(s.month_outstanding ?? 0)}`))
  }
}

export function renderMpContract(root: ParentNode, detail: Any) {
  const sc = root.querySelector('#sc-mp-contract')
  const body = sc?.querySelector('.phone .body')
  if (!sc || !body) return
  const c = detail.contract
  const recs: Any[] = detail.records
  const titleRow = body.children[1] as HTMLElement | undefined
  if (titleRow && titleRow.children.length >= 2) {
    titleRow.children[0].textContent = `合同 ${c.contract_no}`
    const st = titleRow.children[1] as HTMLElement
    const LC: Record<string, [string, string]> = { leasing: ['在租', 'b-ok'], amended: ['在租', 'b-ok'], expired: ['已到期', 'b-warn'], vacating: ['退租中', 'b-warn'], terminated: ['已终止', 'b-gray'], signed: ['已签约', 'b-info'], draft: ['草稿', 'b-gray'], pending_sign: ['待签约', 'b-info'] }
    const [t, cls] = LC[c.lc] ?? [c.lc, 'b-gray']
    st.className = `badge ${cls}`
    st.textContent = t
  }
  const sub = body.children[2] as HTMLElement | undefined
  if (sub) sub.textContent = `${c.tenant} · ${c.unit_summary}`
  const recv = recs.reduce((a, r) => a + r.amount, 0)
  const got = recs.reduce((a, r) => a + r.received, 0)
  const boxes = (body.children[3]?.children ?? []) as HTMLCollection
  ;[recv, got, recv - got].forEach((v, i) => { const val = boxes[i]?.children[1]; if (val) val.textContent = yuan(v) })
  const hs = Array.from(body.querySelectorAll('.mp-h'))
  const recH = hs.find((h) => h.textContent === '收款记录')
  if (recH) {
    let n = recH.nextElementSibling
    while (n && n.classList.contains('mp-card')) { const next = n.nextElementSibling; n.remove(); n = next }
    let anchor: Element = recH
    recs.forEach((r, i) => {
      const [label] = billStatus(r as { bill_status: string; overdue_days: number })
      const paid = r.bill_status === 'paid'
      const card = el('div', 'mp-card', undefined, `display:flex;justify-content:space-between;align-items:center${r.bill_status === 'overdue' ? ';border-color:var(--warn)' : ''}`)
      const left = el('div')
      left.append(el('div', undefined, `第 ${i + 1} 期 · ${r.due_date}`, 'font-size:11.5px'), el('div', undefined, `房租 · ${label}`, 'font-size:9.5px;color:#8a96ad'))
      card.append(left, el('span', undefined, paid ? `已收 ${fmtMoney(r.received)}` : `待付 ${fmtMoney(r.outstanding)}`,
        `font-size:11px;font-weight:${paid ? 600 : 700};color:${paid ? 'var(--ok)' : 'var(--warn)'}`))
      anchor.after(card)
      anchor = card
    })
  }
}
