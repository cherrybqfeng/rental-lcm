// 佣金：计提明细表 + 上方两张费用卡（取所选合同的中介费 / 招商服务费）。确认 / 结算调用真实接口。
import { fmtMoney } from './contracts'

type Any = Record<string, any>

const el = <K extends keyof HTMLElementTagNameMap>(tag: K, cls?: string, text?: string, style?: string) => {
  const e = document.createElement(tag)
  if (cls) e.className = cls
  if (text !== undefined) e.textContent = text
  if (style) e.setAttribute('style', style)
  return e
}
export const STATUS_CLS: Record<string, string> = { 待确认: 'b-warn', 待结算: 'b-info', 部分: 'b-warn', 结清: 'b-ok', 作废: 'b-gray' }
export const actionOf = (status: string): 'confirm' | 'settle' | null =>
  status === '待确认' ? 'confirm' : status === '待结算' || status === '部分' ? 'settle' : null

const basisText = (c: Any) => (c.fee_type === '中介费' ? `月租金 × ${c.months ?? '—'}` : `${c.basis} × ${c.days ?? '—'} 天`)

export function commRow(c: Any, agentName: (id: string | null) => string): HTMLTableRowElement {
  const tr = el('tr')
  tr.dataset.settle = c.settle_no
  tr.dataset.contract = c.contract_id
  const ch = el('td', undefined, c.agent_id ? `${agentName(c.agent_id)} ` : '直客 ')
  ch.append(el('span', 'mono', c.agent_id ?? '—', 'color:#8a96ad'))
  const st = el('td'); st.append(el('span', `badge ${STATUS_CLS[c.status] ?? 'b-gray'}`, c.status))
  const act = actionOf(c.status)
  const op = el('td', act ? 'lnk' : undefined, act === 'confirm' ? '确认' : act === 'settle' ? '结算' : '')
  if (act) op.dataset.action = act
  tr.append(el('td', 'mono', c.contract_id), ch, el('td', undefined, c.reverse_ref ? `${c.fee_type}（冲回）` : c.fee_type),
    el('td', 'mono', basisText(c)), el('td', 'num', fmtMoney(c.amount)), st, op)
  return tr
}

function dl(card: Element, label: string, value: string) {
  const dt = Array.from(card.querySelectorAll('.dl .dt')).find((e) => e.textContent === label)
  const dv = dt?.nextElementSibling
  if (!dv) return
  dv.textContent = value
  if (dv.nextElementSibling) { dv.nextElementSibling.textContent = ''; dv.nextElementSibling.className = '' }
}

function fillCard(card: Element, c: Any | undefined, ch: string) {
  const amt = card.querySelector<HTMLElement>('span.mono[style*="18px"], span.mono[style*="font-size: 18px"]') ??
    Array.from(card.querySelectorAll<HTMLElement>('span.mono')).find((s) => /^¥/.test(s.textContent ?? ''))
  if (amt) amt.textContent = c ? fmtMoney(c.amount) : '—'
  dl(card, '收款渠道', ch)
  if (!c) return
  if (c.fee_type === '中介费') {
    dl(card, '计费规则', `${c.first_sign ? '首签' : '续约'} = 月租金 × ${c.months} 个月`)
    dl(card, '基数（月租金）', fmtMoney(c.basis))
    dl(card, '月数', String(c.months))
    const tag = card.querySelector('.badge.b-ok')
    if (tag) tag.textContent = c.first_sign ? '首签判定：首次签约' : '续约'
  } else {
    dl(card, '单日签约租金', `¥${Number(c.basis).toFixed(2)}`)
    dl(card, '签约面积', '—')
    dl(card, '天数档位', `${c.days} 天`)
  }
}

export function renderCommission(root: ParentNode, comms: Any[], agents: Any[], selected?: string) {
  const sc = root.querySelector('#sc-commission')
  const body = sc?.querySelector('table.tb tbody')
  if (!sc || !body) return
  const name = (id: string | null) => agents.find((a) => a.agent_id === id)?.agent ?? id ?? '直客'
  body.replaceChildren(...comms.map((c) => commRow(c, name)))
  const no = selected ?? comms[0]?.contract_id
  const mine = comms.filter((c) => c.contract_id === no && !c.reverse_ref)
  const h1 = sc.querySelector('.pagehead h1')
  if (h1) h1.textContent = no ? `佣金计提 · 合同 ${no}` : '佣金计提'
  const agentId = mine[0]?.agent_id ?? null
  const ag = agents.find((a) => a.agent_id === agentId)
  const sub = sc.querySelector('.pagehead .sub')
  if (sub) sub.textContent = ag ? `渠道：${ag.agent} ${ag.agent_id}（${ag.agent_type} · ${ag.settle_cycle}）｜ 一单一费、独立出单、不与租金账单混编` : '一单一费、独立出单、不与租金账单混编'
  const cards = sc.querySelectorAll('.grid2 > .card')
  const chan = ag ? `${ag.agent} ${ag.agent_id}（${ag.agent_type}）` : '—'
  fillCard(cards[0], mine.find((c) => c.fee_type === '中介费'), chan)
  fillCard(cards[1], mine.find((c) => c.fee_type === '招商服务费'), chan)
}
