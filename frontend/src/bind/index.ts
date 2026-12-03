// 数据绑定层：在不改动画面模板（保证与原型一致）的前提下，登录后用 API 数据就地替换演示数据。
// 画面 DOM 由 fidelity.test.ts 守护；本层只在运行时、登录成功后改写文本与表格行。
import { api, ApiError, token } from '../api/client'
import { renderContracts } from './contracts'
import { renderTenants } from './tenants'
import { renderLedger } from './ledger'
import { bindPayments, type PayApi } from './payments'
import { renderReminders } from './reminders'
import { renderDetail } from './detail'
import { bindWizard } from './wizard'
import { renderAgents } from './agents'
import { renderCommission, actionOf } from './commission'
import { renderExits } from './exits'
import { bindExitActions } from './exitActions'
import { openForm } from './form'
import { renderMatrix, renderUnitModal } from './matrix'
import { renderAccounts, renderAccountPanel, bindAccountActions, renderRoles, bindPermSave, renderAudit, renderPolicy, type AdminDeps } from './admin'
import { renderMpHome, renderMpContract } from './mp'
import { fmtMoney } from './contracts'

function toast(msg: string) {
  let t = document.getElementById('bindToast')
  if (!t) {
    t = document.createElement('div')
    t.id = 'bindToast'
    t.style.cssText =
      'position:fixed;top:16px;left:50%;transform:translateX(-50%);background:#1d2433;color:#fff;padding:9px 18px;border-radius:8px;font-size:13px;z-index:9999'
    document.body.appendChild(t)
  }
  t.textContent = msg
  t.style.display = 'block'
  setTimeout(() => (t!.style.display = 'none'), 3500)
}

function show(screen: string) {
  document.querySelector<HTMLElement>(`.sbtn[data-s="${screen}"]`)?.click()
}

function setMe(user: { name: string; role?: string; role_name?: string }) {
  const label = `${user.name} · ${user.role_name ?? user.role ?? ''}`
  document.querySelectorAll('.side .me').forEach((me) => {
    const av = me.querySelector('.av')
    if (av) av.textContent = user.name.slice(0, 1)
    // 保留头像节点，仅替换其后的文本
    Array.from(me.childNodes).forEach((n) => n.nodeType === Node.TEXT_NODE && n.remove())
    me.append(document.createTextNode(label))
  })
}

async function refreshBadge() {
  const r = await api<{ unread: number }>('/reminders?page_size=1')
  document.querySelectorAll('.side .nav .bdg').forEach((b) => (b.textContent = String(r.unread)))
}

let contractsCache: any[] = []

export async function loadContracts(root: ParentNode = document) {
  const data = await api('/contracts?page_size=200')
  contractsCache = data.items
  renderContracts(root, data)
}

export async function loadDetail(no: string, root: ParentNode = document) {
  const [c, u, p] = await Promise.all([
    api(`/contracts/${encodeURIComponent(no)}`),
    api(`/contracts/${encodeURIComponent(no)}/units`),
    api(`/contracts/${encodeURIComponent(no)}/payment-plan`),
  ])
  renderDetail(root, c, u.items, p)
}

let wizard: ReturnType<typeof bindWizard> | null = null

/** 合同目录：行点击进详情；「＋ 新增合同」进向导；向导「取消」回目录 */
export function bindContractNav(root: ParentNode = document) {
  root.querySelector('#sc-contracts table.tb tbody')?.addEventListener('click', async (e) => {
    const tr = (e.target as HTMLElement).closest<HTMLElement>('tr[data-no]')
    if (!tr?.dataset.no) return
    try {
      await loadDetail(tr.dataset.no)
      show('detail')
    } catch (err) {
      toast(err instanceof ApiError ? err.message : '网络错误，请稍后重试')
    }
  })
  root.querySelector('#sc-contracts .pagehead .acts .btn-p')?.addEventListener('click', async () => {
    if (!token.get()) return
    show('wizard')
    await wizard?.load()
  })
  root.querySelector('#sc-wizard .pagehead .acts button')?.addEventListener('click', () => show('contracts'))
  wizard = bindWizard(root, async (no) => {
    await Promise.allSettled([loadContracts(root)])
    try { await loadDetail(no, root); show('detail') } catch { show('contracts') }
  }, toast)
}

export async function loadTenants(root: ParentNode = document) {
  renderTenants(root, await api('/tenants?page_size=200'))
}

let pay: PayApi | null = null

export async function loadLedger(root: ParentNode = document) {
  const data = await api('/receivables?page_size=200')
  renderLedger(root, data)
  pay?.setBills(data.items)
}

/** 台账：行内「核销」与「＋ 登记收款」打开真实核销弹层；侧栏用户块点击退出登录 */
function bindLedgerAndLogout(root: ParentNode = document) {
  pay = bindPayments(async () => { await Promise.allSettled([loadLedger(root), loadTenants(root), loadContracts(root)]) }, toast)
  root.querySelector('#sc-ledger table.tb tbody')?.addEventListener('click', (e) => {
    const bill = (e.target as HTMLElement).closest<HTMLElement>('.lnk[data-pay]')?.dataset.pay
    if (bill) pay?.open(bill)
  })
  root.addEventListener('click', async (e) => {
    const me = (e.target as HTMLElement).closest<HTMLElement>('.side .me')
    if (!me || !token.get()) return
    if (!window.confirm('确认退出登录？')) return
    try { await api('/auth/logout', { method: 'POST' }) } catch { /* 令牌可能已失效，照常清理 */ }
    token.clear()
    location.reload() // 还原所有画面（含因无权限被清空的画面），回到登录
  })
  root.querySelectorAll<HTMLElement>('.side .me').forEach((m) => { m.style.cursor = 'pointer'; m.title = '点击退出登录' })
}

export async function loadReminders(root: ParentNode = document) {
  const [rules, msgs] = await Promise.all([api('/reminders/rules'), api('/reminders?page_size=100')])
  renderReminders(root, rules, msgs)
  document.querySelectorAll('.side .nav .bdg').forEach((b) => (b.textContent = String(msgs.unread)))
}

/** 提醒页按钮：全部已读 / 手动扫描（原型脚本只做演示，这里补真实调用，随后刷新） */
function bindReminderActions(root: ParentNode = document) {
  const btns = root.querySelectorAll<HTMLButtonElement>('#sc-reminder .pagehead .acts button')
  const run = (b: HTMLButtonElement | undefined, path: string, ok: string) =>
    b?.addEventListener('click', async () => {
      if (!token.get()) return
      try {
        await api(path, { method: 'POST' })
        await loadReminders(root)
        toast(ok)
      } catch (err) {
        toast(err instanceof ApiError ? err.message : '网络错误，请稍后重试')
      }
    })
  run(btns[0], '/reminders/scan', '扫描完成')
  run(btns[1], '/reminders/read-all', '已全部标为已读')
}

export async function loadAgents(root: ParentNode = document) {
  const [agents, comms, rules] = await Promise.all([api('/agents'), api('/commissions?page_size=200'), api('/agents/agency-fee-rules')])
  renderAgents(root, agents, comms.items, rules)
}

let commCache: { comms: any[]; agents: any[] } = { comms: [], agents: [] }
export async function loadCommission(root: ParentNode = document, selected?: string) {
  const [agents, comms] = await Promise.all([api('/agents'), api('/commissions?page_size=200')])
  commCache = { comms: comms.items, agents }
  renderCommission(root, comms.items, agents, selected)
}

/** 佣金表：点行切换上方费用卡；「确认 / 结算」调用真实接口（结算金额为该单全部未付，需二次确认） */
function bindCommissionActions(root: ParentNode = document) {
  const body = root.querySelector('#sc-commission table.tb tbody')
  body?.addEventListener('click', async (e) => {
    const tr = (e.target as HTMLElement).closest<HTMLElement>('tr[data-settle]')
    if (!tr) return
    const act = (e.target as HTMLElement).closest<HTMLElement>('td[data-action]')?.dataset.action
    const c = commCache.comms.find((x) => x.settle_no === tr.dataset.settle)
    if (!act) return renderCommission(root, commCache.comms, commCache.agents, tr.dataset.contract)
    if (!c || actionOf(c.status) !== act) return
    if (act === 'settle' && !window.confirm(`确认结算 ${c.settle_no}：${fmtMoney(c.outstanding)}？`)) return
    try {
      await api(`/commissions/${encodeURIComponent(c.settle_no)}/${act}`, { method: 'POST', body: act === 'settle' ? { amount: c.outstanding } : {} })
      await Promise.allSettled([loadCommission(root, c.contract_id), loadAgents(root)])
      toast(act === 'confirm' ? '已确认计提' : '已记录结算')
    } catch (err) { toast(err instanceof ApiError ? err.message : '网络错误，请稍后重试') }
  })
  root.querySelector('#sc-commission .pagehead .acts .btn-p')?.addEventListener('click', async () => {
    const todo = commCache.comms.filter((c) => c.status === '待确认')
    if (!todo.length) return toast('没有待确认的计提单')
    if (!window.confirm(`确认全部 ${todo.length} 张待确认计提单？`)) return
    const rs = await Promise.allSettled(todo.map((c) => api(`/commissions/${encodeURIComponent(c.settle_no)}/confirm`, { method: 'POST', body: {} })))
    await Promise.allSettled([loadCommission(root), loadAgents(root)])
    const bad = rs.filter((r) => r.status === 'rejected').length
    toast(bad ? `已确认 ${rs.length - bad} 张，${bad} 张失败` : `已确认 ${rs.length} 张`)
  })
}

let exitCtl: ReturnType<typeof bindExitActions> | null = null

export async function loadExits(root: ParentNode = document) {
  const r = await api('/exits?page_size=200')
  renderExits(root, r.items, (scene) => (window as any).exitScene?.(scene), (e) => exitCtl?.setCurrent(e))
}

/** 退租办理动作：发起 / 测算 / 押金 / 完成当前步 / 完结 / 取消；办完刷新退租页与合同目录 */
function bindExits(root: ParentNode = document) {
  exitCtl = bindExitActions(root, {
    form: openForm,
    contracts: () => contractsCache.filter((c) => ['leasing', 'amended', 'expired'].includes(c.lc)),
    confirm: (m) => window.confirm(m),
    notify: toast,
    reload: async () => { await Promise.allSettled([loadExits(root), loadContracts(root)]) },
  })
}

let currentUser: any = null

export async function loadMatrix(root: ParentNode = document) {
  const units = await api('/units')
  renderMatrix(root, units, (u) => renderUnitModal(root, u))
  // 原型里房源弹层底部两个「（演示）」按钮没有真实动作：隐藏，只保留「关闭」
  root.querySelectorAll<HTMLElement>('#unitModal .m-foot button').forEach((b, i) => { if (i > 0) b.style.display = 'none' })
}

// ── 系统管理 ──
let adminState: { users: any[]; roles: any[]; selected: number | null; filter: { q: string; status: string } } = { users: [], roles: [], selected: null, filter: { q: '', status: '' } }
let adminDeps: AdminDeps | null = null

function paintAccounts(root: ParentNode) {
  const sel = adminState.users.find((u) => u.user_id === adminState.selected) ?? adminState.users[0] ?? null
  adminState.selected = sel?.user_id ?? null
  renderAccounts(root, adminState.users, adminState.selected, (u) => { adminState.selected = u.user_id; paintAccounts(root) }, adminState.filter)
  if (adminDeps) renderAccountPanel(root, sel, adminDeps)
}

export async function loadAdmin(root: ParentNode = document) {
  const [users, roles] = await Promise.all([api('/admin/users'), api('/admin/roles')])
  adminState.users = users.items
  adminState.roles = roles.items
  paintAccounts(root)
  const perms: Record<string, any[]> = {}
  await Promise.all(roles.items.map(async (r: any) => { perms[r.name] = (await api(`/admin/roles/${r.role_id}/permissions`)).items }))
  renderRoles(root, roles.items, perms)
  renderPolicy(root)
  try { const a = await api('/admin/audit-logs?page_size=100'); renderAudit(root, a.items, a.total) }
  catch (e) { if (e instanceof ApiError && e.status === 403) root.querySelector('#sc-roles #sys-audit')?.replaceChildren(Object.assign(document.createElement('div'), { className: 'hint', textContent: '当前角色无权查看变更留痕。' })) }
}

function bindAdmin(root: ParentNode = document) {
  adminDeps = {
    form: openForm, confirm: (m) => window.confirm(m), notify: toast,
    reload: async () => { await loadAdmin(root) },
    showSecret: (title, lines) => { void openForm({ title, submit: '我已记录', fields: [{ key: 'pw', label: lines[0], value: lines[0].split('：').slice(1).join('：'), full: true }], sub: lines[1] }) },
  }
  bindAccountActions(root, adminDeps, () => adminState.roles)
  bindPermSave(root, adminDeps, () => adminState.roles)
  const search = root.querySelector<HTMLInputElement>('#sc-roles #sys-acct .filters input.inp')
  search?.addEventListener('input', () => { adminState.filter.q = search.value; paintAccounts(root) })
  root.querySelector('#sc-roles #sys-acct .chiprow')?.addEventListener('click', (e) => {
    const chip = (e.target as HTMLElement).closest<HTMLElement>('.chip')
    if (chip) { adminState.filter.status = chip.dataset.status ?? ''; paintAccounts(root) }
  })
}

// ── 小程序（手机预览；用当前 Web 登录态调用 /mp/* 接口） ──
export async function loadMp(root: ParentNode = document) {
  const [home, list] = await Promise.all([api('/mp/home'), api('/mp/contracts?page_size=1')])
  renderMpHome(root, home, currentUser)
  const first = list.items[0]
  if (first) renderMpContract(root, await api(`/mp/contracts/${encodeURIComponent(first.contract_no)}`))
}

/** 无权限（403）的画面：清掉原型演示内容，显示提示，避免用演示数据冒充 */
export function denyScreen(id: string, root: ParentNode = document) {
  const main = root.querySelector(`#${id} .main`)
  if (!main) return
  const h = document.createElement('div')
  h.className = 'hint'
  h.textContent = '当前角色无权查看该页面（由服务端权限控制）。'
  main.replaceChildren(...Array.from(main.children).filter((c) => c.classList.contains('pagehead')), h)
}

async function guard(screen: string, fn: () => Promise<unknown>) {
  try { await fn() } catch (e) { if (e instanceof ApiError && e.status === 403) denyScreen(screen) }
}

async function afterLogin(user: any) {
  currentUser = user
  setMe(user)
  // 单个模块失败（如无权限）不影响其他模块；403 时该画面保留原样
  await Promise.all([
    guard('sc-contracts', () => loadContracts()), guard('sc-tenant', () => loadTenants()),
    guard('sc-ledger', () => loadLedger()), guard('sc-reminder', () => loadReminders()),
    guard('sc-agent', () => loadAgents()), guard('sc-commission', () => loadCommission()),
    guard('sc-exit', () => loadExits()), guard('sc-matrix', () => loadMatrix()),
    guard('sc-roles', () => loadAdmin()), guard('sc-mp-home', () => loadMp()),
  ])
  show('contracts')
}

/** 登录画面：账号/口令框保持原型外观（div.v），运行时变为可编辑；口令以圆点显示、明文只在内存。 */
let enterChangePassword: (() => void) | null = null

/** 登录画面：账号/口令框保持原型外观（div.v），运行时变为可编辑；口令以圆点显示、明文只在内存。
 *  首次登录（must_change_password）时复用同一组框改为「原口令 / 新口令」，改密成功后进入系统。 */
export function bindLogin(root: ParentNode = document) {
  const sc = root.querySelector('#sc-login')
  if (!sc) return
  const vs = sc.querySelectorAll<HTMLElement>('.fld .v')
  const [acct, pwd] = [vs[0], vs[1]]
  const btn = sc.querySelector<HTMLButtonElement>('button.btn-p')
  if (!acct || !pwd || !btn) return
  const labels = sc.querySelectorAll<HTMLElement>('.fld label')
  const title = Array.from(sc.querySelectorAll<HTMLElement>('div')).find((d) => d.children.length === 0 && d.textContent === '账号登录')
  // 清空后空 div 会塌陷：按原型文字态的高度撑住，保证外观不变
  const h = Math.max(acct.offsetHeight, pwd.offsetHeight)
  if (h > 0) acct.style.minHeight = pwd.style.minHeight = `${h}px`
  acct.textContent = ''
  pwd.textContent = ''
  let mode: 'login' | 'change' = 'login'
  let pendingUser: any = null
  let secret = ''
  let secret1 = '' // 改密模式下的原口令（第一个框）
  const mask = (el: HTMLElement, v: string) => (el.textContent = '•'.repeat(v.length))
  const setAcctEditable = () => { acct.contentEditable = 'plaintext-only'; acct.spellcheck = false }
  setAcctEditable()
  pwd.tabIndex = 0
  acct.tabIndex = 0
  const feed = (el: HTMLElement, get: () => string, set: (v: string) => void, e: KeyboardEvent) => {
    if (e.key === 'Backspace') set(get().slice(0, -1))
    else if (e.key.length === 1 && !e.ctrlKey && !e.metaKey) set(get() + e.key)
    else return false
    mask(el, get())
    e.preventDefault()
    return true
  }
  pwd.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') return void btn.click()
    feed(pwd, () => secret, (v) => (secret = v), e)
  })
  pwd.addEventListener('paste', (e) => { secret += e.clipboardData?.getData('text') ?? ''; mask(pwd, secret); e.preventDefault() })
  acct.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') { e.preventDefault(); return void pwd.focus() }
    if (mode === 'change') feed(acct, () => secret1, (v) => (secret1 = v), e)
  })
  const reset = () => { secret = ''; secret1 = ''; pwd.textContent = ''; acct.textContent = '' }

  enterChangePassword = () => {
    mode = 'change'
    reset()
    acct.contentEditable = 'inherit'
    if (labels[0]) labels[0].textContent = '原口令'
    if (labels[1]) labels[1].textContent = '新口令（≥8 位，含字母与数字）'
    if (title) title.textContent = '首次登录：请修改口令'
    btn.textContent = '修 改'
    show('login')
    acct.focus()
  }

  btn.addEventListener('click', async () => {
    btn.disabled = true
    try {
      if (mode === 'login') {
        const username = (acct.textContent ?? '').trim()
        if (!username || !secret) return toast('请输入账号与口令')
        const r = await api('/auth/login', { method: 'POST', body: { username, password: secret } })
        token.set(r.token)
        secret = ''
        pwd.textContent = ''
        if (r.user?.must_change_password) { pendingUser = r.user; return enterChangePassword?.() }
        await afterLogin(r.user)
      } else {
        if (!secret1 || !secret) return toast('请输入原口令与新口令')
        await api('/auth/password', { method: 'POST', body: { old_password: secret1, new_password: secret } })
        reset()
        mode = 'login'
        if (labels[0]) labels[0].textContent = '账号'
        if (labels[1]) labels[1].textContent = '口令'
        if (title) title.textContent = '账号登录'
        btn.textContent = '登 录'
        setAcctEditable()
        toast('口令已修改，请重新登录')
        token.clear() // 改密会使其他会话失效；统一重新登录
        pendingUser = null
      }
    } catch (err) {
      secret = ''
      pwd.textContent = ''
      if (mode === 'change') { secret1 = ''; acct.textContent = '' }
      toast(err instanceof ApiError ? err.message : '网络错误，请稍后重试')
    } finally {
      btn.disabled = false
    }
  })
}

export async function initBinding() {
  bindLogin()
  bindReminderActions()
  bindContractNav()
  bindExits()
  bindAdmin()
  bindLedgerAndLogout()
  bindCommissionActions()
  if (token.get()) {
    try {
      const me = await api('/auth/me')
      if (me.user?.must_change_password) return enterChangePassword?.()
      await afterLogin(me.user)
    } catch {
      token.clear()
    }
  }
}
