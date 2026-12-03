// 合同详情：基本信息 / 房号清单 / 收款计划 三个页签用 API 数据就地改写；其余页签尚未接入，清空演示内容并提示。
import { fmtMoney, fmtArea, lcLabel } from './contracts'
import { billStatus } from './ledger'

type Any = Record<string, any>

function td(text: string, cls?: string): HTMLTableCellElement {
  const c = document.createElement('td')
  if (cls) c.className = cls
  c.textContent = text
  return c
}
function badgeTd(text: string, cls: string): HTMLTableCellElement {
  const c = document.createElement('td')
  const s = document.createElement('span')
  s.className = `badge ${cls}`
  s.textContent = text
  c.append(s)
  return c
}
const dash = (v: unknown) => (v === null || v === undefined || v === '' ? '—' : String(v))

/** 在 .dl 里按标签找到 .dt，改写紧随其后的 .dv 与第三列徽标（badge 缺省则清空，避免遗留演示结论） */
function setRow(root: ParentNode, label: string, value: string | Node[], badge?: [string, string]) {
  const dt = Array.from(root.querySelectorAll('.dl .dt')).find((e) => e.textContent === label)
  const dv = dt?.nextElementSibling
  if (!dt || !dv) return
  if (typeof value === 'string') dv.textContent = value
  else dv.replaceChildren(...value)
  const third = dv.nextElementSibling
  if (third) {
    third.textContent = badge ? badge[0] : ''
    third.className = badge ? `badge ${badge[1]}` : ''
  }
}

const span = (text: string, cls?: string, style?: string) => {
  const s = document.createElement('span')
  if (cls) s.className = cls
  if (style) s.setAttribute('style', style)
  s.textContent = text
  return s
}

export function renderDetail(root: ParentNode, c: Any, units: Any[], plan: { items: Any[]; total: number }) {
  const sc = root.querySelector('#sc-detail')
  if (!sc) return
  const [label, cls] = lcLabel(c.lc)
  const h1 = sc.querySelector('.pagehead h1')
  if (h1) h1.textContent = `合同 ${c.contract_no} · ${c.tenant}`
  const sub = sc.querySelector('.pagehead .sub')
  if (sub) {
    const esc = c.escalation ? ` · 第 2 年起递增 ${+(c.escalation * 100).toFixed(2)}%` : ''
    sub.textContent = `${dash(c.unit_summary)} · ${fmtArea(c.area).replace(/\.00$/, '')}㎡ · ${dash(c.pay_terms)}${esc}`
  }
  const st = sc.querySelector('.pagehead .acts .badge')
  if (st) {
    st.className = 'badge ' + cls
    st.setAttribute('style', 'padding:5px 12px')
    st.textContent = `${label} ${c.lc}`
  }
  const bar = sc.querySelector('.urlbar')
  if (bar) bar.textContent = `${location.origin}/contracts/${c.contract_no}`

  // 基本信息
  const basic = sc.querySelector('#dt-basic')!
  const freeDays = c.free_start && c.free_end
    ? Math.round((Date.parse(c.free_end) - Date.parse(c.free_start)) / 864e5) + 1 : 0
  setRow(basic, '签约日', dash(c.sign_date))
  setRow(basic, '生效日', dash(c.effective_date))
  setRow(basic, '交付日', dash(c.delivery_date))
  setRow(basic, '装修期', c.fit_out_from ? `${c.fit_out_from.slice(5)} ~ ${c.fit_out_to?.slice(5) ?? '—'}` : '—')
  setRow(basic, '免租期', c.free_start ? `${c.free_start.slice(5)} ~ ${c.free_end?.slice(5) ?? '—'}（${freeDays} 天）` : '—')
  setRow(basic, '起租日', dash(c.rent_start))
  setRow(basic, '到期日', dash(c.end_date))
  setRow(basic, '退租交还日', dash(c.vacate_date))
  setRow(basic, '月租金', fmtMoney(c.monthly_rent))
  setRow(basic, '日单价', c.price_day != null ? `¥${Number(c.price_day).toFixed(2)} /㎡·天` : '—')
  setRow(basic, '物业单价', '—')
  setRow(basic, '押金', `${dash(c.pay_terms)} · ${fmtMoney(c.deposit_amount ?? 0)}`)
  setRow(basic, '递增', c.escalation ? `第 2 年起 ${+(c.escalation * 100).toFixed(2)}% · 基数=${dash(c.escalation_base)}` : '无')
  const hi = c.concession_rate != null && c.concession_rate > 0.08
  setRow(basic, 'NER', c.ner != null ? `¥${Number(c.ner).toFixed(2)} /㎡·天` : '—',
    c.concession_rate != null ? [`让利 ${(c.concession_rate * 100).toFixed(1)}%`, hi ? 'b-warn' : 'b-ok'] : undefined)
  setRow(basic, '承租方', [document.createTextNode(`${c.tenant} `), span(dash(c.tenant_id), 'mono', 'color:#8a96ad')])
  setRow(basic, '签约主体', '—')
  setRow(basic, '成交渠道', dash(c.agent_id))
  setRow(basic, '主要联系人', '—')
  setRow(basic, '是否开票', c.tax_included ? '是' : '否')
  setRow(basic, '税率快照', c.tax_point != null ? `${+(c.tax_point * 100).toFixed(2)}%` : '—')
  setRow(basic, '收款账号快照', dash(c.account_no))
  setRow(basic, '签署方式 / 状态', `${dash(c.sign_mode)} / ${dash(c.sign_status)}`)
  setRow(basic, '法定送达地址', dash(c.notice_address))
  setRow(basic, '备案号 / 续租通知', `— / 提前 ${dash(c.renew_notice_days)} 天`)
  setRow(basic, '风险等级 / 退租复原', `${dash(c.risk_level)} / —`)

  // 房号清单
  const ub = sc.querySelector('#dt-units tbody')
  if (ub) {
    ub.replaceChildren(...units.map((u) => {
      const p = String(u.unit_id).split('|')
      const tr = document.createElement('tr')
      const gone = !!u.end_date && u.unit_status !== '在租'
      if (gone) tr.setAttribute('style', 'color:#8a96ad')
      tr.append(td(u.unit_id, 'mono'), td(p[0] ? `${p[0]} 号楼` : '—'), td(p[1] ?? '—'), td('—'),
        td(fmtArea(u.rent_area), 'num'), td('—'),
        u.is_primary ? badgeTd('是', 'b-ok') : td('—'),
        td(dash(u.start_date), 'mono'), td(dash(u.end_date), 'mono'), td(dash(u.split_from), 'mono'),
        badgeTd(dash(u.unit_status), u.unit_status === '在租' ? 'b-ok' : 'b-gray'))
      return tr
    }))
    const tot = sc.querySelector('#dt-units .card.t > div:last-child .mono')
    if (tot) tot.textContent = `${fmtArea(units.filter((u) => !u.end_date).reduce((a, u) => a + u.rent_area, 0))} ㎡`
  }

  // 收款计划
  const pb = sc.querySelector('#dt-plan tbody')
  if (pb) {
    pb.replaceChildren(...plan.items.map((r, i) => {
      const [bl, bc] = billStatus(r as { bill_status: string; overdue_days: number })
      const tr = document.createElement('tr')
      tr.append(td(String(i + 1)), td(r.period_from.slice(0, 7), 'mono'), td(`${r.period_from} ~ ${r.period_to}`, 'mono'),
        td(r.due_date.slice(5), 'mono'), td(fmtMoney(r.amount), 'num'),
        td(r.tax_point != null ? `${+(r.tax_point * 100).toFixed(2)}%` : '—', 'mono'), td(dash(r.account_id), 'mono'),
        badgeTd(bl, bc), document.createElement('td'))
      return tr
    }))
    const foot = sc.querySelector('#dt-plan .card.t > div:last-child')
    if (foot?.children[0]) {
      foot.children[0].textContent = `合计（${plan.items.length} 期 · ${dash(c.pay_terms)} · 首期 period_from = rent_start）`
      if (foot.children[1]) foot.children[1].textContent = fmtMoney(plan.total)
    }
  }

  // 未接入的页签：清掉演示内容，避免与真实合同混淆
  ;['dt-records', 'dt-changes', 'dt-approvals', 'dt-docs'].forEach((id) => {
    const pane = sc.querySelector(`#${id}`)
    if (!pane) return
    const h = document.createElement('div')
    h.className = 'hint'
    h.textContent = '本页签尚未接入真实数据。'
    pane.replaceChildren(h)
  })
}
