// 合同目录：用 API 数据重建 <tbody> 行，标记（class / 列顺序）与原型一致；一律用 textContent，杜绝 XSS。
export interface ContractItem {
  contract_no: string
  tenant: string
  unit_summary: string
  area: number
  monthly_rent: number
  rent_start: string
  end_date: string
  lc: string
  ner?: number | null
  concession_rate?: number | null
}

const LC: Record<string, [string, string]> = {
  draft: ['草稿', 'b-gray'],
  pending_sign: ['待签约', 'b-info'],
  signed: ['已签约', 'b-info'],
  leasing: ['在租', 'b-ok'],
  amended: ['在租', 'b-ok'],
  expired: ['已到期', 'b-warn'],
  vacating: ['退租中', 'b-warn'],
  terminated: ['已终止', 'b-gray'],
}

export const lcLabel = (lc: string): [string, string] => LC[lc] ?? [lc, 'b-gray']

export const fmtArea = (n: number) => n.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
export const fmtMoney = (n: number) => '¥' + fmtArea(n)

function td(text: string, cls?: string): HTMLTableCellElement {
  const c = document.createElement('td')
  if (cls) c.className = cls
  c.textContent = text
  return c
}

function badge(text: string, cls: string): HTMLSpanElement {
  const s = document.createElement('span')
  s.className = `badge ${cls}`
  s.textContent = text
  return s
}

export function contractRow(c: ContractItem): HTMLTableRowElement {
  const tr = document.createElement('tr')
  tr.dataset.no = c.contract_no
  tr.append(td(c.contract_no, 'mono'), td(c.tenant), td(c.unit_summary, 'mono'), td(fmtArea(c.area), 'num'),
    td(fmtMoney(c.monthly_rent), 'num'), td(c.rent_start, 'mono'), td(c.end_date, 'mono'))
  const [label, cls] = LC[c.lc] ?? [c.lc, 'b-gray']
  const st = document.createElement('td')
  st.append(badge(label, cls))
  const cc = document.createElement('td')
  if (c.concession_rate != null && c.concession_rate > 0.08) {
    cc.append(badge(`让利 ${(c.concession_rate * 100).toFixed(1)}% ⚠`, 'b-warn'))
  } else if (c.ner != null) {
    cc.append(badge(`NER ¥${c.ner.toFixed(2)}`, 'b-ok'))
  } else {
    cc.textContent = '—'
  }
  const act = td('详情', 'lnk')
  tr.append(st, cc, act)
  return tr
}

export function renderContracts(
  root: ParentNode,
  data: { items: ContractItem[]; total: number; summary?: { area: number; by_lc?: Record<string, number> } },
) {
  const sc = root.querySelector('#sc-contracts')
  const body = sc?.querySelector('table.tb tbody')
  if (!sc || !body) return
  body.replaceChildren(...data.items.map(contractRow))
  const by = data.summary?.by_lc ?? {}
  const sum = (...k: string[]) => k.reduce((a, x) => a + (by[x] ?? 0), 0)
  const sub = sc.querySelector('.pagehead .sub')
  if (sub) {
    sub.textContent =
      `在租 ${sum('leasing', 'amended')} · 已到期 ${sum('expired')} · 退租中 ${sum('vacating')} · 已终止 ${sum('terminated')}` +
      ` ｜ 面积合计 ${Math.round(data.summary?.area ?? 0).toLocaleString('en-US')} ㎡`
  }
  const cnt = sc.querySelector('.filters')?.lastElementChild // 取筛选条最后一个元素：不依赖行内样式文本（浏览器可能规范化它）
  if (cnt) cnt.textContent = `共 ${data.total} 条`
  // 表尾分页文案（原型为「共 131 条 ＜ 1 2 3 … 22 ＞」）：一页取全，只保留真实总数
  sc.querySelectorAll('span').forEach((e) => {
    if (e.children.length === 0 && /^共 [\d,]+ 条\s*＜/.test(e.textContent ?? '')) e.textContent = `共 ${data.total} 条`
  })
}
