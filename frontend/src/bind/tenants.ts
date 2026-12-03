// 客户列表：行标记同原型 tr.ten-row；文本一律 textContent。
import { fmtMoney } from './contracts'

export interface TenantItem {
  tenant_id: string
  name: string
  tenant_type: string
  contact: string
  phone: string
  credit_level: string
  contract_count: number
  outstanding: number
}

const LEVEL: Record<string, string> = { A: 'b-ok', B: 'b-info', C: 'b-bad' }
const MUTED = 'color:#8a96ad;font-size:10.5px'

function td(cls?: string): HTMLTableCellElement {
  const c = document.createElement('td')
  if (cls) c.className = cls
  return c
}

export function tenantRow(t: TenantItem): HTMLTableRowElement {
  const tr = document.createElement('tr')
  tr.className = 'ten-row'
  tr.dataset.ten = t.tenant_id
  const name = td()
  const b = document.createElement('b')
  b.textContent = t.name
  const id = document.createElement('div')
  id.className = 'mono'
  id.setAttribute('style', MUTED)
  id.textContent = t.tenant_id
  name.append(b, id)
  const type = td()
  type.textContent = t.tenant_type
  const contact = td()
  const ph = document.createElement('span')
  ph.className = 'mono'
  ph.setAttribute('style', MUTED)
  ph.textContent = t.phone
  contact.append(document.createTextNode(t.contact), document.createElement('br'), ph)
  const lv = td()
  const badge = document.createElement('span')
  badge.className = `badge ${LEVEL[t.credit_level] ?? 'b-gray'}`
  badge.textContent = t.credit_level || '—'
  lv.append(badge)
  const cnt = td('num')
  cnt.textContent = String(t.contract_count)
  const out = td('num')
  out.textContent = fmtMoney(t.outstanding)
  if (t.outstanding <= 0) out.setAttribute('style', 'color:var(--ok)')
  else if (t.outstanding >= 10000) out.setAttribute('style', 'color:var(--bad);font-weight:700')
  else out.setAttribute('style', 'color:var(--warn)')
  const op = td('lnk')
  op.textContent = '详情'
  tr.append(name, type, contact, lv, cnt, out, op)
  return tr
}

export function renderTenants(root: ParentNode, data: { items: TenantItem[]; total: number }) {
  const sc = root.querySelector('#sc-tenant')
  const body = sc?.querySelector('table.tb tbody')
  if (!sc || !body) return
  body.replaceChildren(...data.items.map(tenantRow))
  const sub = sc.querySelector('.pagehead .sub')
  if (sub?.textContent) sub.textContent = sub.textContent.replace(/^[\d,]+ 户/, `${data.total} 户`)
  sc.querySelectorAll('div').forEach((d) => {
    if (d.children.length === 0 && /^共 [\d,]+ 户/.test(d.textContent ?? ''))
      d.textContent = d.textContent!.replace(/^共 [\d,]+ 户/, `共 ${data.total} 户`)
  })
}
