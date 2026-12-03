// 系统管理：账号、角色与权限矩阵、变更留痕；登录与安全策略页显示真实生效的策略（只读）。
import { api, ApiError } from '../api/client'
import type { FormSpec } from './form'

type Any = Record<string, any>

const el = <K extends keyof HTMLElementTagNameMap>(tag: K, cls?: string, text?: string, style?: string) => {
  const e = document.createElement(tag)
  if (cls) e.className = cls
  if (text !== undefined) e.textContent = text
  if (style) e.setAttribute('style', style)
  return e
}
const badge = (t: string, c: string) => el('span', `badge ${c}`, t)
const dash = (v: unknown) => (v === null || v === undefined || v === '' ? '—' : String(v))
const MUTED = 'color:#8a96ad;font-size:11.5px'

const mfaOn = (u: Any) => !!u.mfa_type && !['none', '无'].includes(String(u.mfa_type))
export const ROLE_BADGE: Record<string, string> = { 系统管理员: 'b-info', 决策人: 'b-purple', 招商: 'b-ok', 财务: 'b-warn', 物业: 'b-gray' }
export const STATUS_BADGE: Record<string, string> = { 启用: 'b-ok', 停用: 'b-gray', 锁定: 'b-bad', 待激活: 'b-info' }
export const LEVEL_SYMBOL: Record<string, string> = { full: '●', read: '○', none: '—' }
export const SYMBOL_LEVEL: Record<string, string> = { '●': 'full', '○': 'read', '—': 'none' }
const SYMBOL_COLOR: Record<string, string> = { '—': '#c3cede', '○': 'var(--brand)', '●': 'var(--ok)' }

// ───────────── 账号 ─────────────
export function accountRow(u: Any, selected: boolean): HTMLTableRowElement {
  const tr = el('tr', `acct-row${selected ? ' on' : ''}`)
  tr.dataset.acct = String(u.user_id)
  const dept = el('td', undefined, dash(u.dept))
  if (u.post) dept.append(el('span', undefined, ` · ${u.post}`, MUTED))
  const role = el('td'); role.append(badge(u.role || '未分配', ROLE_BADGE[u.role] ?? 'b-gray'))
  const st = el('td'); st.append(badge(u.status, STATUS_BADGE[u.status] ?? 'b-gray'))
  const mono = (t: string) => { const c = el('td'); c.append(el('span', 'mono', t)); return c }
  tr.append(mono(dash(u.emp_no)), (() => { const c = el('td'); c.append(el('b', undefined, u.name)); return c })(), mono(u.username), dept, role,
    el('td', undefined, dash(u.data_scope)), el('td', undefined, mfaOn(u) ? u.mfa_type : '未开启'), st,
    mono(dash(u.last_login_at)), el('td', undefined, String(u.failed_count ?? 0), 'text-align:center;color:#8a96ad'))
  return tr
}

export interface AdminDeps {
  form: (spec: FormSpec) => Promise<Any | null>
  confirm: (m: string) => boolean
  notify: (m: string) => void
  reload: () => Promise<void>
  /** 新建账号后展示一次性口令 */
  showSecret: (title: string, lines: string[]) => void
}

export function renderAccountPanel(root: ParentNode, u: Any | null, d: AdminDeps) {
  const box = root.querySelector('#sc-roles #acctPanels')
  if (!box) return
  if (!u) { box.replaceChildren(el('div', 'hint', '没有账号')); return }
  const dl = (rows: [string, string | Node][]) => {
    const x = el('div', 'dl', undefined, 'grid-template-columns:repeat(2,auto)')
    for (const [k, v] of rows) { const dv = el('span', 'dv'); dv.append(typeof v === 'string' ? document.createTextNode(v) : v); x.append(el('span', 'dt', k), dv) }
    return x
  }
  const card = (title: string, ...kids: Node[]) => { const c = el('div', 'card'); c.append(el('h3', undefined, title), ...kids); return c }
  const roles = el('div', 'chiprow'); (u.role_ids?.length ? [u.role] : []).forEach((r: string) => roles.append(el('span', 'chip on', r)))
  const actions = el('div', 'filters', undefined, 'margin-bottom:0')
  const act = (text: string, cls: string, fn: () => void) => { const b = el('button', `btn ${cls}`, text); b.addEventListener('click', fn); return b }
  const status = async (action: 'disable' | 'enable' | 'unlock', label: string) => {
    const f = await d.form({ title: `${label}账号 ${u.username}`, submit: `确认${label}`, danger: action === 'disable',
      fields: [{ key: 'reason', label: '原因', required: true, full: true, placeholder: '写入审计' }] })
    if (!f) return
    try { await api(`/admin/users/${u.user_id}/status`, { method: 'POST', body: { action, reason: f.reason } }); await d.reload(); d.notify(`已${label}：${u.username}`) }
    catch (e) { d.notify(e instanceof ApiError ? e.message : '网络错误，请稍后重试') }
  }
  if (u.status === '停用') actions.append(act('启用账号', 'btn-p', () => status('enable', '启用')))
  else { if (u.status === '锁定') actions.append(act('解锁', 'btn-p', () => status('unlock', '解锁'))); actions.append(act('停用账号', 'btn-w', () => status('disable', '停用'))) }
  const grid = el('div', 'grid2')
  grid.append(
    card('账号档案', dl([['工号', dash(u.emp_no)], ['姓名', u.name], ['登录账号', u.username], ['手机', dash(u.phone)], ['邮箱', dash(u.email)],
      ['部门', dash(u.dept)], ['岗位', dash(u.post)], ['有效期至', dash(u.valid_to)]])),
    card('角色与数据范围', roles, el('div', undefined, undefined, 'border-top:1px dashed var(--line);margin:12px 0'),
      dl([['主角色', dash(u.role)], ['数据范围', dash(u.data_scope)]])),
    card('登录与安全', dl([['下次登录强制改密', u.must_change_password ? '是' : '否'], ['双因素 MFA', mfaOn(u) ? u.mfa_type : '未开启'],
      ['失败次数', String(u.failed_count ?? 0)], ['锁定至', dash(u.locked_until)], ['最近登录', dash(u.last_login_at)]])),
    card('账号操作', actions))
  const wrap = el('div', 'acct-detail', undefined, undefined)
  wrap.append(grid)
  box.replaceChildren(wrap)
}

export function renderAccounts(root: ParentNode, users: Any[], selectedId: number | null, onSelect: (u: Any) => void, filter: { q: string; status: string } = { q: '', status: '' }) {
  const sc = root.querySelector('#sc-roles #sys-acct')
  const first = sc?.querySelector('tr.acct-row')
  const body = first?.parentElement
  if (!sc || !body) return
  const count = (s: string) => users.filter((u) => u.status === s).length
  const kv = sc.querySelectorAll('.kpis .kpi .v')
  const mfa = users.filter(mfaOn).length
  const stale = users.filter((u) => !u.last_login_at || Date.parse(String(u.last_login_at).replace(' ', 'T')) < Date.now() - 90 * 864e5).length
  const vals = [String(users.length), `${count('启用')} / ${count('停用')}`, `${mfa} / ${users.length}`, String(stale)]
  kv.forEach((e, i) => { if (vals[i] !== undefined) e.textContent = vals[i] })
  const chips = sc.querySelectorAll('.chiprow .chip')
  const labels: [string, number][] = [['全部', users.length], ['启用', count('启用')], ['待激活', count('待激活')], ['锁定', count('锁定')], ['停用', count('停用')]]
  chips.forEach((c, i) => { if (labels[i]) { c.textContent = `${labels[i][0]} ${labels[i][1]}`; (c as HTMLElement).dataset.status = i === 0 ? '' : labels[i][0] } })
  const q = filter.q.trim().toLowerCase()
  const rows = users.filter((u) => (!filter.status || u.status === filter.status) && (!q || `${u.name} ${u.username} ${u.phone ?? ''}`.toLowerCase().includes(q)))
  body.replaceChildren(...rows.map((u) => {
    const tr = accountRow(u, u.user_id === selectedId)
    tr.addEventListener('click', () => onSelect(u))
    return tr
  }))
  const h3 = sc.querySelector('.card > h3'); if (h3) h3.textContent = `账号（${rows.length}）`
  const warn = sc.querySelector('.warnbar')
  if (warn) { const none = users.filter((u) => !u.role).length; warn.textContent = `口径：账号 = 人 + 角色 + 数据范围 + 登录安全策略四条腿；缺一条即视为未受控账号（当前未分配角色 ${none} 个）。` }
}

export function bindAccountActions(root: ParentNode, d: AdminDeps, roles: () => Any[]) {
  const btn = root.querySelector<HTMLElement>('#sc-roles .pagehead .acts .btn-p')
  if (!btn) return
  btn.removeAttribute('onclick')
  btn.addEventListener('click', async () => {
    const list = roles()
    const v = await d.form({ title: '新增账号', sub: '一次性口令仅显示一次；首次登录须改密', submit: '创建账号', fields: [
      { key: 'username', label: '登录账号', required: true, placeholder: '如 zs.zhou' },
      { key: 'name', label: '姓名', required: true },
      { key: 'role', label: '角色', type: 'select', required: true, options: list.map((r) => ({ value: r.name, label: r.name })) },
      { key: 'data_scope', label: '数据范围', type: 'select', value: '本部门', options: ['全部', '本部门及下属', '本部门', '仅本人'].map((x) => ({ value: x, label: x })) },
      { key: 'emp_no', label: '工号', placeholder: '如 E-013' }, { key: 'dept', label: '部门' }, { key: 'post', label: '岗位', full: true },
    ] })
    if (!v) return
    try {
      const r = await api('/admin/users', { method: 'POST', body: v })
      await d.reload()
      d.showSecret(`账号 ${r.username} 已创建`, [`一次性口令：${r.temp_password}`, '请当面或经安全渠道转交；仅此一次显示，首次登录须修改口令。'])
    } catch (e) { d.notify(e instanceof ApiError ? e.message : '网络错误，请稍后重试') }
  })
}

// ───────────── 角色与权限 ─────────────
export function renderRoles(root: ParentNode, roles: Any[], perms: Record<string, Any[]>) {
  const sc = root.querySelector('#sc-roles #sys-role')
  if (!sc) return
  const cards = sc.querySelector('#roleCards')
  if (cards) {
    cards.replaceChildren(...roles.map((r) => {
      const c = el('div', 'rc'); c.dataset.role = r.name
      const head = el('div', undefined, undefined, 'display:flex;align-items:center;gap:8px')
      head.append(el('b', undefined, r.name, 'font-size:12.5px'), ...(r.is_system ? [badge('系统内置 · 不可删除', 'b-gray')] : []))
      c.append(head, el('div', undefined, dash(r.description), 'font-size:11px;color:#5b6673;margin-top:2px'), el('div', undefined, `成员 ${r.member_count} 人`, 'font-size:11px;color:#8a96ad;margin-top:3px'))
      c.addEventListener('click', () => (window as Any).showRole?.(c, r.name))
      return c
    }))
  }
  sc.querySelectorAll<HTMLElement>('.perm-cell').forEach((td) => {
    const [code, role] = (td.dataset.perm ?? '|').split('|')
    const lv = perms[role]?.find((p) => p.code === code)?.level ?? 'none'
    const sym = LEVEL_SYMBOL[lv]
    td.textContent = sym
    td.style.color = SYMBOL_COLOR[sym]
    td.dataset.orig = sym
    td.removeAttribute('data-changed')
  })
  const bar = sc.querySelector<HTMLElement>('#permBar'); if (bar) bar.style.display = 'none'
}

export function collectPermChanges(root: ParentNode): Record<string, { code: string; level: string }[]> {
  const out: Record<string, { code: string; level: string }[]> = {}
  root.querySelectorAll<HTMLElement>('#sys-role .perm-cell[data-changed="1"]').forEach((td) => {
    const [code, role] = (td.dataset.perm ?? '|').split('|')
    ;(out[role] ??= []).push({ code, level: SYMBOL_LEVEL[(td.textContent ?? '').trim()] ?? 'none' })
  })
  return out
}

export function bindPermSave(root: ParentNode, d: AdminDeps, roles: () => Any[]) {
  const btns = root.querySelectorAll<HTMLElement>('#sys-role .card.t button')
  const [save, discard] = [btns[0], btns[1]]
  save?.removeAttribute('onclick')
  discard?.removeAttribute('onclick')
  save?.addEventListener('click', async () => {
    const ch = collectPermChanges(root)
    const n = Object.values(ch).reduce((a, x) => a + x.length, 0)
    if (!n) return d.notify('没有未保存的权限变更')
    const f = await d.form({ title: `保存 ${n} 项权限变更`, sub: '保存后即时生效并写入审计', submit: '确认保存', fields: [
      { key: 'reason', label: '变更原因', required: true, full: true, placeholder: '如：财务需编辑收款计划' }] })
    if (!f) return
    try {
      for (const [role, items] of Object.entries(ch)) {
        const r = roles().find((x) => x.name === role)
        if (r) await api(`/admin/roles/${r.role_id}/permissions`, { method: 'PUT', body: { items, reason: f.reason } })
      }
      await d.reload()
      d.notify(`已保存 ${n} 项权限变更`)
    } catch (e) { d.notify(e instanceof ApiError ? e.message : '网络错误，请稍后重试'); await d.reload().catch(() => {}) }
  })
  discard?.addEventListener('click', async () => { await d.reload(); d.notify('已还原为服务端当前版本') })
}

// ───────────── 留痕 / 策略 ─────────────
export function renderAudit(root: ParentNode, items: Any[], total: number) {
  const sc = root.querySelector('#sc-roles #sys-audit')
  const body = sc?.querySelector('table.tb tbody')
  if (!sc || !body) return
  body.replaceChildren(...items.map((a) => {
    const tr = el('tr')
    const ty = el('td'); ty.append(badge(a.action, 'b-info'))
    const rs = el('td', undefined, undefined, 'text-align:center'); rs.append(badge(a.result === '被拒' ? '被拒' : '成功', a.result === '被拒' ? 'b-bad' : 'b-ok'))
    const ba = a.before_after && Object.keys(a.before_after).length ? JSON.stringify(a.before_after) : ''
    const ip = el('td'); ip.append(el('span', 'mono', dash(a.source_ip)))
    tr.append(el('td', undefined, a.acted_at), el('td', undefined, dash(a.actor), 'text-align:center'), ty,
      el('td', undefined, `${dash(a.ref_type)} ${dash(a.ref_id)}`.trim()), el('td', undefined, [a.note, ba].filter(Boolean).join(' ') || '—'), ip, rs)
    return tr
  }))
  const h3 = sc.querySelector('.card > h3'); if (h3 && !h3.querySelector('.cnt')) h3.append(el('span', 'badge b-gray cnt', `共 ${total} 条`, 'margin-left:6px'))
}

export function renderPolicy(root: ParentNode) {
  const pane = root.querySelector('#sc-roles #sys-policy')
  if (!pane) return
  const rows: [string, string][] = [['口令', '至少 8 位，须含字母与数字；口令以 bcrypt 存储'], ['首次登录', '新建账号 / 初始管理员须先修改口令（服务端强制）'],
    ['失败锁定', '连续失败 5 次锁定 15 分钟，全程留痕'], ['会话', '12 小时有效，可吊销；停用账号立即踢出全部会话'], ['登录限流', '同一 IP 20 次 / 分钟（网关另有限流）']]
  const t = el('table', 'tb'); const tb = el('tbody')
  rows.forEach(([k, v]) => { const tr = el('tr'); const a = el('td'); a.append(el('b', undefined, k)); tr.append(a, el('td', undefined, v)); tb.append(tr) })
  t.append(tb)
  const card = el('div', 'card'); card.append(el('h3', undefined, '当前生效策略（只读）'), t)
  pane.replaceChildren(card, el('div', 'hint', '策略项的在线修改（含双人复核）尚未接入；以上为服务端当前实际生效的值。IP 白名单、双因素 TOTP 校验尚未实现。', 'margin-top:14px'))
}
