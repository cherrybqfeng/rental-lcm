// 新建合同向导：把原型的展示框变成可录入（外观不变），数据来自 API；提交走 POST /contracts + 送审。
import { api, ApiError } from '../api/client'
import { fmtArea, fmtMoney } from './contracts'

type Any = Record<string, any>
export interface Concession { kind: string; months?: number; per_sqm?: number; pct?: number }

export interface WizardState {
  tenant: Any | null
  units: { unit_id: string; rent_area: number }[]
  dates: Record<string, string>
  quarterly: number
  escalationPct: number
  escalationBase: string
  chips: string[]
  freeMode: string
}

const DATE_KEYS: [string, string][] = [
  ['签约日', 'sign_date'], ['生效日', 'effective_date'], ['交付日', 'delivery_date'], ['验收完成日', 'acceptance_date'],
  ['装修期起', 'fit_out_from'], ['装修期止', 'fit_out_to'], ['免租期起', 'free_start'], ['免租期止', 'free_end'],
  ['起租日', 'rent_start'], ['到期日', 'end_date'],
]
const MUTED = 'color:#8a96ad;font-size:10.5px'
const DATE_RE = /^\d{4}-\d{2}-\d{2}$/

const el = <K extends keyof HTMLElementTagNameMap>(tag: K, cls?: string, text?: string, style?: string) => {
  const e = document.createElement(tag)
  if (cls) e.className = cls
  if (text !== undefined) e.textContent = text
  if (style) e.setAttribute('style', style)
  return e
}
const badge = (text: string, cls: string) => el('span', `badge ${cls}`, text)

export function parseChip(text: string): Concession | null {
  const t = text.replace(/[✓\s]+$/, '')
  let m: RegExpMatchArray | null
  if ((m = t.match(/免租\D*(\d+)\s*个?月/))) return { kind: '免租', months: +m[1] }
  if ((m = t.match(/装修补贴\D*(\d+(?:\.\d+)?)/))) return { kind: '装修补贴', per_sqm: +m[1] }
  if ((m = t.match(/年付\D*(\d+)\s*折/))) return { kind: '年付折扣', pct: +((100 - +m[1]) / 100).toFixed(4) }
  if (/递增冻结/.test(t)) return { kind: '递增冻结' }
  if (/物业减免/.test(t)) return { kind: '物业减免' }
  if (/押金减半/.test(t)) return { kind: '押金减半' }
  return null
}

export const totalArea = (s: WizardState) => s.units.reduce((a, u) => a + u.rent_area, 0)
export const listPrice = (s: WizardState) => {
  const a = totalArea(s)
  return a > 0 && s.quarterly > 0 ? (s.quarterly / 3) * 12 / 365 / a : 0
}
export const concessions = (s: WizardState) => s.chips.map(parseChip).filter(Boolean) as Concession[]

export function buildPayload(s: WizardState) {
  const d = s.dates
  const p: Any = {
    tenant_id: s.tenant?.tenant_id,
    units: s.units,
    escalation_rate: s.escalationPct / 100,
    rent_concessions: concessions(s),
    monthly_rent: +(s.quarterly / 3).toFixed(2),
    rent_free_mode: s.freeMode,
  }
  for (const [, k] of DATE_KEYS) if (d[k]) p[k] = d[k]
  return p
}

export function validate(s: WizardState): string[] {
  const out: string[] = []
  if (!s.tenant) out.push('请选择客户')
  else if (s.tenant.blacklist_flag) out.push('黑名单客户不得新建合同')
  else if (['未查', '拒绝'].includes(s.tenant.kyc_status)) out.push('客户准入未通过')
  if (!s.units.length) out.push('请选择房号')
  for (const [lab, k] of DATE_KEYS) {
    if (['acceptance_date', 'fit_out_from', 'fit_out_to', 'free_start', 'free_end'].includes(k)) continue
    if (!s.dates[k]) out.push(`请填写${lab}`)
  }
  for (const [lab, k] of DATE_KEYS) if (s.dates[k] && !DATE_RE.test(s.dates[k])) out.push(`${lab}格式须为 YYYY-MM-DD`)
  if (!(s.quarterly > 0)) out.push('请填写季度租金')
  return out
}

export function bindWizard(root: ParentNode, onCreated: (no: string) => void, notify: (m: string) => void) {
  const sc = root.querySelector<HTMLElement>('#sc-wizard')
  if (!sc) return { load: async () => {}, state: null as unknown as WizardState }
  const state: WizardState = { tenant: null, units: [], dates: {}, quarterly: 0, escalationPct: 0, escalationBase: '上一年度租金', chips: [], freeMode: '' }
  const pane = (n: number) => sc.querySelector<HTMLElement>(`[data-pane="${n}"]`)!
  let tenants: Any[] = []
  let units: Any[] = []
  let quote: Any | null = null
  let idemKey = ''

  const dlSet = (scope: ParentNode, label: string, value: string | Node[], b?: [string, string]) => {
    const dt = Array.from(scope.querySelectorAll('.dl .dt')).find((e) => e.textContent === label)
    const dv = dt?.nextElementSibling
    if (!dv) return
    if (typeof value === 'string') dv.textContent = value
    else dv.replaceChildren(...value)
    const third = dv.nextElementSibling
    if (third) { third.textContent = b ? b[0] : ''; third.className = b ? `badge ${b[1]}` : '' }
  }

  // ── 第 1 步：客户 ──
  const p1 = pane(1)
  const renderRightTenant = () => {
    const t = state.tenant
    const card = p1.querySelectorAll('.card')[1]
    const h3 = card.querySelector('h3')!
    h3.replaceChildren(document.createTextNode(`已选客户 · ${t ? t.name : '未选择'} `),
      ...(t ? [Object.assign(badge(`${t.credit_level || '—'} 级`, 'b-info'), { style: 'margin-left:4px' })] : []))
    const v = (x: unknown) => (x === null || x === undefined || x === '' ? '—' : String(x))
    dlSet(card, '客户编号', v(t?.tenant_id))
    dlSet(card, '类型 / 信用代码', t ? `${t.tenant_type} · ${v(t.credit_code || t.id_no)}` : '—')
    dlSet(card, '法定代表人', v(t?.legal_rep))
    dlSet(card, '行业', v(t?.industry))
    const canSign = !!t && !t.blacklist_flag && t.kyc_status === '通过'
    dlSet(card, '准入结论', v(t?.kyc_status), t ? [t.blacklist_flag ? '黑名单' : canSign ? '可签约' : '不可签约', canSign ? 'b-ok' : 'b-bad'] : undefined)
    dlSet(card, '获客渠道', v(t?.source_channel))
    dlSet(card, '首次签约日', v(t?.first_sign_date))
    card.querySelector('h4')!.textContent = `联系人（${t?.contact ? 1 : 0}）`
    const cb = card.querySelector('table.tb tbody')!
    cb.replaceChildren(...(t?.contact ? [(() => {
      const tr = el('tr')
      const ph = el('td', 'mono', v(t.phone))
      const def = el('td'); def.append(badge('是', 'b-ok'))
      tr.append(el('td', undefined, t.contact), el('td', undefined, '—'), ph, def)
      return tr
    })()] : []))
    const ok = card.querySelector<HTMLElement>('.okbar')!
    const warn = card.querySelector<HTMLElement>('.warnbar')!
    ok.style.display = warn.style.display = t ? '' : 'none'
    if (t) {
      ok.textContent = `未收合计 ${fmtMoney(t.outstanding ?? 0)}（全部合同）`
      warn.style.display = (t.outstanding ?? 0) > 0 ? '' : 'none'
    }
  }
  const renderTenantRows = () => {
    const tb = p1.querySelector('table.tb tbody')!
    tb.replaceChildren(...tenants.map((t) => {
      const sel = state.tenant?.tenant_id === t.tenant_id
      const tr = el('tr')
      if (sel) tr.setAttribute('style', 'background:#eef4ff')
      const mark = el('td'); if (sel) mark.append(badge('✓', 'b-info'))
      const name = el('td'); name.append(el('b', undefined, t.name), el('div', 'mono', t.tenant_id, MUTED))
      const lv = el('td'); lv.append(badge(t.credit_level || '—', ({ A: 'b-ok', B: 'b-info', C: 'b-bad' } as Any)[t.credit_level] ?? 'b-gray'))
      const kyc = el('td'); kyc.append(badge(t.kyc_status || '—', t.kyc_status === '通过' ? 'b-ok' : 'b-warn'))
      tr.append(mark, name, el('td', undefined, t.tenant_type), lv, kyc, el('td', undefined, t.contact || '—'),
        el('td', 'mono', t.phone || '—'), el('td', 'num', String(t.contract_count ?? 0)), el('td', 'num', fmtMoney(t.outstanding ?? 0)))
      tr.addEventListener('click', () => { state.tenant = t; renderTenantRows(); renderRightTenant(); refresh() })
      return tr
    }))
    const foot = p1.querySelector('.card.t > div:last-child span')
    if (foot) foot.textContent = `共 ${tenants.length} 户 ｜ 点击行选中`
  }

  // ── 第 2 步：房源 ──
  const p2 = pane(2)
  const renderUnits = () => {
    const tb = p2.querySelector('table.tb tbody')!
    const rows = units.filter((u) => !['在租', '退租中'].includes(u.unit_status))
    tb.replaceChildren(...rows.map((u) => {
      const picked = state.units.some((x) => x.unit_id === u.unit_id)
      const ok = u.unit_status === '空置'
      const tr = el('tr')
      if (picked) tr.setAttribute('style', 'background:#eef4ff')
      else if (!ok) tr.setAttribute('style', 'color:#8a96ad')
      const mark = el('td'); if (picked) mark.append(badge('✓', 'b-info')); else if (!ok) mark.append(badge('✕', 'b-gray'))
      const parts = String(u.unit_id).split('|')
      const st = el('td'); st.append(badge(u.unit_status, ok ? 'b-gray' : 'b-info'))
      tr.append(mark, el('td', 'mono', u.unit_id), el('td', undefined, parts[0] ? `${parts[0]} 号楼` : '—'), el('td', undefined, u.block || parts[1] || '—'),
        el('td', undefined, u.floor_num != null ? `${u.floor_num} 层` : '—'), el('td', 'num', fmtArea(u.rent_area ?? 0)), el('td', undefined, '—'), st, el('td', 'num', '—'))
      if (ok) tr.addEventListener('click', () => {
        const i = state.units.findIndex((x) => x.unit_id === u.unit_id)
        if (i >= 0) state.units.splice(i, 1); else state.units.push({ unit_id: u.unit_id, rent_area: u.rent_area })
        renderUnits(); refresh()
      })
      else tr.title = '锁定 / 整备中的房号须先解锁后方可签约'
      return tr
    }))
    const card = p2.querySelectorAll('.card')[1]
    card.querySelector('h3')!.textContent = `已选房号（${state.units.length}）`
    const box = card
    const picks = Array.from(card.querySelectorAll(':scope > div')).filter((d) => d.querySelector('.lnk'))
    picks.forEach((e) => e.remove())
    state.units.slice().reverse().forEach((u) => {
      const row = el('div', undefined, undefined, 'display:flex;align-items:center;gap:8px;background:#eef4ff;border-radius:8px;padding:10px 12px;margin-bottom:10px')
      const rm = el('span', 'lnk', '移除', 'margin-left:auto')
      rm.addEventListener('click', () => { state.units = state.units.filter((x) => x.unit_id !== u.unit_id); renderUnits(); refresh() })
      row.append(el('span', 'mono', u.unit_id, 'font-weight:700'), el('span', undefined, `${fmtArea(u.rent_area)} ㎡`, 'font-size:12px;color:#5b6673'), rm)
      box?.insertBefore(row, card.querySelector('.dl'))
    })
    dlSet(card, '合计计租面积', `${fmtArea(totalArea(state))} ㎡`)
    dlSet(card, '面积口径', '—'); dlSet(card, '交付标准', '—'); dlSet(card, '预计交付日', '—'); dlSet(card, '拆分子房间', '—')
  }

  // ── 第 3 步：日期（可录入） ──
  const p3 = pane(3)
  const editable = (v: HTMLElement, ph = '') => { v.textContent = ''; v.contentEditable = 'plaintext-only'; v.spellcheck = false; v.title = ph }
  const fieldByLabel = (scope: ParentNode, label: string) =>
    Array.from(scope.querySelectorAll<HTMLElement>('.wiz-form .fld')).find((f) => f.querySelector('label')?.textContent?.startsWith(label))?.querySelector<HTMLElement>('.v')
  for (const [lab, key] of DATE_KEYS) {
    const v = fieldByLabel(p3, lab)
    if (!v) continue
    editable(v, 'YYYY-MM-DD')
    v.removeAttribute('style'); v.classList.add('mono')
    v.addEventListener('input', () => { state.dates[key] = (v.textContent ?? '').trim(); refresh() })
    v.addEventListener('blur', () => {
      if (key !== 'free_end' || !DATE_RE.test(state.dates.free_end ?? '')) return
      const nx = new Date(Date.parse(state.dates.free_end + 'T00:00:00Z') + 864e5).toISOString().slice(0, 10)
      state.dates.rent_start = nx
      const rs = fieldByLabel(p3, '起租日'); if (rs) rs.textContent = nx
      refresh()
    })
  }
  const fm = fieldByLabel(p3, '免租性质'); if (fm) { editable(fm); fm.addEventListener('input', () => { state.freeMode = (fm.textContent ?? '').trim() }) }
  const days = fieldByLabel(p3, '免租天数'); if (days) days.textContent = '—'
  p3.querySelectorAll('.grid3, .okbar').forEach((e) => e.remove())
  Array.from(p3.querySelectorAll('div')).filter((d) => d.querySelectorAll(':scope > .badge').length > 3).forEach((e) => e.remove())

  // ── 第 4 步：租金与优惠 ──
  const p4 = pane(4)
  const q = fieldByLabel(p4, '季度租金'); const area = fieldByLabel(p4, '计租面积')
  const esc = fieldByLabel(p4, '递增规则'); const base = fieldByLabel(p4, '递增基数')
  if (q) { editable(q, '元/季，不含税'); q.parentElement?.querySelectorAll(':scope > div:not(.v)').forEach((e) => e.remove())
    q.addEventListener('input', () => { state.quarterly = parseFloat((q.textContent ?? '').replace(/[,¥\s]/g, '')) || 0; refresh() }) }
  if (esc) { editable(esc, '每年递增百分比，如 5'); esc.addEventListener('input', () => { state.escalationPct = parseFloat(esc.textContent ?? '') || 0; refresh() }) }
  if (base) { editable(base); base.textContent = state.escalationBase; base.addEventListener('input', () => { state.escalationBase = (base.textContent ?? '').trim() || '上一年度租金' }) }
  p4.querySelectorAll('.chip').forEach((c) => {
    c.classList.remove('on')
    c.addEventListener('click', () => {
      c.classList.toggle('on')
      state.chips = Array.from(p4.querySelectorAll('.chip.on')).map((x) => x.textContent ?? '')
      refresh()
    })
  })
  const calcRows = p4.querySelectorAll<HTMLElement>('.calc .row')
  const setCalc = (i: number, v: string) => { const t = calcRows[i]?.lastElementChild; if (t) t.textContent = v }
  const nerBox = p4.querySelector<HTMLElement>('.calc .ner .v')
  const warnBar = p4.querySelector<HTMLElement>('.calc .warnbar')
  const calcNote = Array.from(p4.querySelectorAll<HTMLElement>('.calc .hint')).pop()
  if (calcNote) calcNote.remove()
  const clearCalc = () => { quote = null; for (let i = 0; i < calcRows.length; i++) setCalc(i, '—'); if (nerBox) nerBox.textContent = '—'; if (warnBar) warnBar.style.display = 'none' }
  clearCalc()
  let timer: ReturnType<typeof setTimeout> | undefined
  const recalc = () => {
    if (area) area.textContent = fmtArea(totalArea(state))
    const d = state.dates
    if (!(listPrice(state) > 0) || !DATE_RE.test(d.rent_start ?? '') || !DATE_RE.test(d.end_date ?? '')) return clearCalc()
    clearTimeout(timer)
    timer = setTimeout(async () => {
      try {
        quote = await api('/quotes/calc', { method: 'POST', body: {
          area: totalArea(state), list_price: listPrice(state).toFixed(4), rent_start: d.rent_start, end_date: d.end_date,
          escalation: state.escalationPct / 100, concessions: concessions(state) } })
      } catch { return clearCalc() }
      setCalc(0, fmtMoney(quote!.monthly_rent)); setCalc(1, fmtMoney(quote!.total_receivable))
      setCalc(2, `−${fmtMoney(quote!.total_concession)}`)
      if (nerBox) nerBox.textContent = `¥${Number(quote!.ner).toFixed(2)}`
      if (warnBar) { warnBar.style.display = quote!.warn ? '' : 'none'; if (quote!.warn) warnBar.textContent = quote!.warn }
      ;[3, 4, 5].forEach((ri, i) => { const y = quote!.yearly[i]; setCalc(ri, y ? fmtMoney(y.gross) : '—') })
      refresh(true)
    }, 300)
  }

  // ── 第 5 步：确认 ──
  const p5 = pane(5)
  const checkBox = p5.querySelectorAll('.card')[1].querySelector('h3 + div')!
  const renderSummary = () => {
    const d = state.dates
    const s5 = p5.querySelectorAll('.card')[0]
    dlSet(s5, '客户', state.tenant ? `${state.tenant.name}（${state.tenant.tenant_id} · ${state.tenant.credit_level || '—'} 级）` : '—')
    dlSet(s5, '房号', state.units.length ? state.units.map((u) => u.unit_id).join('、') + ` · ${fmtArea(totalArea(state))} ㎡` : '—')
    dlSet(s5, '租期', d.rent_start && d.end_date ? `${d.rent_start} ~ ${d.end_date}` : '—')
    dlSet(s5, '免租 / 递增', `${d.free_start && d.free_end ? '有免租' : '无免租'} · ${state.escalationPct ? `每年 ${state.escalationPct}%` : '无递增'}`)
    dlSet(s5, '月租金 / 全周期应收', quote ? `${fmtMoney(quote.monthly_rent)} / ${fmtMoney(quote.total_receivable)}` : '—')
    dlSet(s5, 'NER / 让利率', quote ? `¥${Number(quote.ner).toFixed(2)} · ${(quote.concession_rate * 100).toFixed(1)}%` : '—',
      quote?.warn ? ['＞8% 待复核', 'b-warn'] : undefined)
    dlSet(s5, '付款 / 押金', quote ? `押三付三 · ${fmtMoney(quote.monthly_rent * 3)}` : '—')
    dlSet(s5, '签约主体 / 税率', '由服务端按默认主体填充'); dlSet(s5, '收款账号', '由服务端按默认户快照')
    const errs = validate(state)
    const items: Node[] = []
    ;(errs.length ? errs : ['必填项齐备']).forEach((m) => { items.push(badge(errs.length ? '✕' : '✓', errs.length ? 'b-bad' : 'b-ok'), document.createTextNode(` ${m}`), el('br')) })
    if (quote?.warn) items.push(badge('⚠', 'b-warn'), document.createTextNode(` ${quote.warn}（标记复核，不阻断）`))
    checkBox.replaceChildren(...items)
  }
  const refresh = (fromCalc = false) => { idemKey = ''; renderSummary(); if (!fromCalc) recalc() }

  const submit = p5.querySelector<HTMLButtonElement>('button.btn-p')
  submit?.addEventListener('click', async () => {
    const errs = validate(state)
    if (errs.length) return notify(errs[0])
    idemKey ||= (globalThis.crypto?.randomUUID?.() ?? String(Date.now()))
    submit.disabled = true
    try {
      const body = buildPayload(state)
      const c = await api('/contracts', { method: 'POST', body, headers: { 'Idempotency-Key': idemKey } })
      await api(`/contracts/${c.contract_no}/transitions`, { method: 'POST', body: { to: 'pending_sign' } })
      notify(`合同 ${c.contract_no} 已提交送审`)
      onCreated(c.contract_no)
    } catch (e) {
      const det = e instanceof ApiError && Array.isArray(e.details) ? `：${e.details.map((x: Any) => x.reason).join('；')}` : ''
      notify(e instanceof ApiError ? e.message + det : '网络错误，请稍后重试')
    } finally { submit.disabled = false }
  })

  const load = async () => {
    const [t, u] = await Promise.allSettled([api('/tenants?page_size=200'), api('/units')])
    tenants = t.status === 'fulfilled' ? t.value.items : []
    units = u.status === 'fulfilled' ? u.value : []
    renderTenantRows(); renderRightTenant(); renderUnits(); renderSummary()
  }
  return { load, state }
}
