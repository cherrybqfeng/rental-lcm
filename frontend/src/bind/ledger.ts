// 收款台账：KPI、明细行与合计行用 API 数据重建，标记同原型。
import { fmtMoney } from './contracts'

export interface Bill {
  bill_no: string
  tenant: string
  due_date: string
  period_from: string
  period_to: string
  cat: string
  amount: number
  received: number
  outstanding: number
  bill_status: string
  overdue_days: number
}
export interface LedgerData {
  items: Bill[]
  total: number
  totals: { receivable: number; received: number; outstanding: number }
}

function td(text: string, cls?: string): HTMLTableCellElement {
  const c = document.createElement('td')
  if (cls) c.className = cls
  c.textContent = text
  return c
}

export function billStatus(b: Pick<Bill, 'bill_status' | 'overdue_days'>): [string, string] {
  return b.bill_status === 'paid' ? ['已核销', 'b-ok']
    : b.bill_status === 'partial' ? ['部分核销', 'b-warn']
    : b.bill_status === 'overdue' ? [`逾期 ${b.overdue_days} 天`, 'b-bad']
    : ['待收', 'b-info']
}

export function billRow(b: Bill): HTMLTableRowElement {
  const tr = document.createElement('tr')
  const out = td(fmtMoney(b.outstanding), 'num')
  if (b.bill_status === 'overdue') out.setAttribute('style', 'color:var(--bad);font-weight:700')
  const [label, cls] = billStatus(b)
  const st = document.createElement('td')
  const badge = document.createElement('span')
  badge.className = `badge ${cls}`
  badge.textContent = label
  st.append(badge)
  const op = document.createElement('td')
  op.className = 'op'
  if (b.outstanding > 0) {
    const l = document.createElement('span')
    l.className = 'lnk'
    l.dataset.pay = b.bill_no
    l.textContent = '核销'
    op.append(l)
  }
  tr.append(td(b.tenant), td(b.due_date, 'mono'), td(`${b.period_from} ~ ${b.period_to}`), td(b.cat),
    td(fmtMoney(b.amount), 'num'), td(fmtMoney(b.received), 'num'), out, st, op)
  tr.dataset.bill = b.bill_no
  return tr
}

export function renderLedger(root: ParentNode, data: LedgerData) {
  const sc = root.querySelector('#sc-ledger')
  const body = sc?.querySelector('table.tb tbody')
  if (!sc || !body) return
  body.replaceChildren(...data.items.map(billRow))
  const { receivable, received, outstanding } = data.totals
  const vals = [fmtMoney(receivable), fmtMoney(received), fmtMoney(outstanding),
    receivable > 0 ? `${((outstanding / receivable) * 100).toFixed(1)}%` : '0.0%']
  sc.querySelectorAll('.kpis .kpi .v').forEach((el, i) => vals[i] !== undefined && (el.textContent = vals[i]))
  const tip = sc.querySelector('#ledgerFilterTip')
  if (tip) tip.textContent = `命中 ${data.total} 行（实时数据）`
  const sum = (k: 'amount' | 'received' | 'outstanding') => data.items.reduce((a, b) => a + b[k], 0)
  sc.querySelectorAll('div').forEach((d) => {
    const first = d.children[0]
    if (first && /^总计（本页/.test(first.textContent ?? '')) {
      first.textContent = `总计（本页 ${data.items.length} 行 / 全量 ${data.total} 行）`
      const nums = d.querySelectorAll('.num')
      ;[sum('amount'), sum('received'), sum('outstanding')].forEach((v, i) => nums[i] && (nums[i].textContent = fmtMoney(v)))
    }
  })
}
