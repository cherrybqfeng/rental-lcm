// 提醒中心：规则表与消息卡用 API 数据重建，卡片标记同原型 .mp-card。
export interface Rule {
  name: string
  channels: string[] | string
  enabled: boolean
}
export interface Msg {
  id: number
  category: string
  title: string
  fire_date: string
  read: boolean
}

function el<K extends keyof HTMLElementTagNameMap>(tag: K, cls?: string, text?: string, style?: string) {
  const e = document.createElement(tag)
  if (cls) e.className = cls
  if (text !== undefined) e.textContent = text
  if (style) e.setAttribute('style', style)
  return e
}

const catClass = (c: string) => (/逾期|催/.test(c) ? 'b-bad' : /到期|退/.test(c) ? 'b-warn' : 'b-info')

export function msgCard(m: Msg): HTMLElement {
  const card = el('div', 'mp-card')
  card.dataset.id = String(m.id)
  if (m.read) card.style.opacity = '.6'
  const head = el('div', undefined, undefined, 'display:flex;gap:8px;align-items:center')
  head.append(el('span', `badge ${catClass(m.category)}`, m.category),
    el('span', undefined, m.fire_date.slice(5) + ' 08:00', 'margin-left:auto;font-size:11px;color:#8a96ad'))
  card.append(head, el('div', undefined, m.title, 'font-size:12.5px;margin-top:6px'))
  return card
}

export function renderReminders(root: ParentNode, rules: Rule[], msgs: { items: Msg[]; unread: number }) {
  const sc = root.querySelector('#sc-reminder')
  if (!sc) return
  const body = sc.querySelector('table.tb tbody')
  if (body && rules.length) {
    body.replaceChildren(...rules.map((r) => {
      const tr = el('tr')
      const sw = el('td')
      sw.append(el('span', `badge ${r.enabled ? 'b-ok' : 'b-gray'}`, r.enabled ? '开' : '关'))
      tr.append(el('td', undefined, r.name),
        el('td', undefined, Array.isArray(r.channels) ? r.channels.join(' + ') : String(r.channels)), sw)
      return tr
    }))
  }
  const list = sc.querySelector('#msgList')
  if (list) list.replaceChildren(...msgs.items.map(msgCard))
  const n = sc.querySelector('#unreadN')
  if (n) n.textContent = String(msgs.unread)
}
