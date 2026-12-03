// 中介：中介列表、全局中介费规则版本表；规则详情等未接入内容清掉并提示。累计佣金由佣金列表按中介汇总。
import { fmtMoney } from './contracts'

type Any = Record<string, any>
const MUTED = 'color:#8a96ad;font-size:10.5px'

const el = <K extends keyof HTMLElementTagNameMap>(tag: K, cls?: string, text?: string, style?: string) => {
  const e = document.createElement(tag)
  if (cls) e.className = cls
  if (text !== undefined) e.textContent = text
  if (style) e.setAttribute('style', style)
  return e
}
const badgeTd = (text: string, cls: string) => {
  const t = el('td'); t.append(el('span', `badge ${cls}`, text)); return t
}

export function agentRow(a: Any, total: number): HTMLTableRowElement {
  const tr = el('tr', 'agt-row')
  tr.dataset.agt = a.agent_id
  const name = el('td'); name.append(el('b', undefined, a.agent), el('div', 'mono', a.agent_id, MUTED))
  const months = a.protection_days ? `${Math.round(a.protection_days / 30)} 个月` : '—'
  tr.append(name, el('td', undefined, a.agent_type), el('td', undefined, '—'), el('td', 'mono', a.settle_cycle || '—'),
    el('td', 'mono', months), badgeTd(a.is_exclusive ? '独家' : '合作中', a.is_exclusive ? 'b-info' : 'b-ok'),
    el('td', 'num', '—'), el('td', 'num', fmtMoney(total)), el('td', 'lnk', '规则'))
  return tr
}

const note = (text: string) => {
  const h = el('div', 'hint', text)
  return h
}

export function renderAgents(root: ParentNode, agents: Any[], comms: Any[], rules: Any[]) {
  const sc = root.querySelector('#sc-agent')
  const first = sc?.querySelector('tr.agt-row')
  const body = first?.parentElement
  if (!sc || !body) return
  const totals: Record<string, number> = {}
  let accrued = 0, due = 0
  comms.filter((c) => c.status !== '作废').forEach((c) => {
    accrued += c.amount; due += c.outstanding
    if (c.agent_id) totals[c.agent_id] = (totals[c.agent_id] ?? 0) + c.amount
  })
  body.replaceChildren(...agents.map((a) => agentRow(a, totals[a.agent_id] ?? 0)))
  const sub = sc.querySelector('.pagehead .sub')
  if (sub) sub.textContent = `在册 ${agents.length} 家 ｜ 中介费为全局规则 · 招商服务费按中介单独立档 ｜ 累计计提 ${fmtMoney(accrued)} · 待支付 ${fmtMoney(due)}`
  const foot = body.closest('.card')?.lastElementChild
  if (foot && !foot.querySelector('table')) foot.textContent = `共 ${agents.length} 家中介 ｜ 累计佣金为该中介全部计提单合计（不含作废）`

  const tables = Array.from(sc.querySelectorAll('table.tb'))
  const byHead = (h: string) => tables.find((t) => t.querySelector('th')?.textContent === h)
  const rt = byHead('版本')?.querySelector('tbody')
  if (rt) {
    rt.replaceChildren(...rules.map((r) => {
      const tr = el('tr')
      tr.append(el('td', 'mono', `V${r.version_no}`), el('td', 'mono', `${r.effective_from} ~ ${r.effective_to ?? '至今'}`),
        el('td', 'num', Number(r.months).toFixed(1)), el('td', 'num', `${r.renew_pct}%`),
        badgeTd(r.effective_to ? '已失效' : '生效中', r.effective_to ? 'b-gray' : 'b-ok'), el('td', 'lnk', '查看'))
      return tr
    }))
  }
  sc.querySelectorAll('table.tb').forEach((t) => {
    if (t.querySelector('th')?.textContent === '天数') {
      const tr = el('tr'); const td = el('td', undefined, '招商服务费天数档位尚未接入真实数据。'); td.colSpan = 5; tr.append(td)
      t.querySelector('tbody')?.replaceChildren(tr)
    }
  })
  sc.querySelectorAll('span.badge[onclick^="showAgent"]').forEach((e) => e.remove())
  const details = sc.querySelectorAll('.agt-detail')
  details.forEach((d, i) => (i === 0 ? d.replaceChildren(note('单个中介的规则详情尚未接入真实数据。')) : d.remove()))
  details[0] && ((details[0] as HTMLElement).style.display = '')
}
