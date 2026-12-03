// 数据绑定层：在不改动画面模板（保证与原型一致）的前提下，登录后用 API 数据就地替换演示数据。
// 画面 DOM 由 fidelity.test.ts 守护；本层只在运行时、登录成功后改写文本与表格行。
import { api, ApiError, token } from '../api/client'
import { renderContracts } from './contracts'
import { renderTenants } from './tenants'
import { renderLedger } from './ledger'
import { renderReminders } from './reminders'
import { renderDetail } from './detail'
import { bindWizard } from './wizard'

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

export async function loadContracts(root: ParentNode = document) {
  renderContracts(root, await api('/contracts?page_size=200'))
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

export async function loadLedger(root: ParentNode = document) {
  renderLedger(root, await api('/receivables?page_size=200'))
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

async function afterLogin(user: any) {
  setMe(user)
  // 单个模块失败（如无权限）不影响其他模块；403 时该画面保留原样
  await Promise.allSettled([loadContracts(), loadTenants(), loadLedger(), loadReminders()])
  show('contracts')
}

/** 登录画面：账号/口令框保持原型外观（div.v），运行时变为可编辑；口令以圆点显示、明文只在内存。 */
export function bindLogin(root: ParentNode = document) {
  const sc = root.querySelector('#sc-login')
  if (!sc) return
  const vs = sc.querySelectorAll<HTMLElement>('.fld .v')
  const [acct, pwd] = [vs[0], vs[1]]
  const btn = sc.querySelector<HTMLButtonElement>('button.btn-p')
  if (!acct || !pwd || !btn) return
  acct.textContent = ''
  pwd.textContent = ''
  acct.contentEditable = 'plaintext-only'
  acct.spellcheck = false
  let secret = ''
  pwd.tabIndex = 0
  pwd.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') return void btn.click()
    if (e.key === 'Backspace') secret = secret.slice(0, -1)
    else if (e.key.length === 1 && !e.ctrlKey && !e.metaKey) secret += e.key
    else return
    pwd.textContent = '•'.repeat(secret.length)
    e.preventDefault()
  })
  pwd.addEventListener('paste', (e) => {
    secret += e.clipboardData?.getData('text') ?? ''
    pwd.textContent = '•'.repeat(secret.length)
    e.preventDefault()
  })
  acct.addEventListener('keydown', (e) => e.key === 'Enter' && (e.preventDefault(), pwd.focus()))
  btn.addEventListener('click', async () => {
    const username = (acct.textContent ?? '').trim()
    if (!username || !secret) return toast('请输入账号与口令')
    btn.disabled = true
    try {
      const r = await api('/auth/login', { method: 'POST', body: { username, password: secret } })
      token.set(r.token)
      secret = ''
      pwd.textContent = ''
      await afterLogin(r.user)
    } catch (err) {
      secret = ''
      pwd.textContent = ''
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
  if (token.get()) {
    try {
      const me = await api('/auth/me')
      await afterLogin(me.user)
    } catch {
      token.clear()
    }
  }
}
