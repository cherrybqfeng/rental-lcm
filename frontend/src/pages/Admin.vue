<script setup lang="ts">
// 系统管理：账号 · 角色与权限矩阵 · 权限项 · 登录与安全策略（只读）· 变更留痕。权限矩阵的修改须填原因，写入审计。
import { computed, reactive, ref, watch } from 'vue'
import { api } from '../api/client'
import Pager from '../components/Pager.vue'
import { usePage } from '../composables/usePage'
import { can } from '../stores/auth'
import { formAction, openForm, toast } from '../stores/dialog'
import { dash } from '../lib/format'
import type { Any } from '../lib/forms'

const confirmBox = async (msg: string): Promise<boolean> => {
  return new Promise((resolve) => {
    const ok = window.confirm(msg)
    resolve(ok)
  })
}

const tab = ref('acct')
const users = ref<Any[]>([])
const roles = ref<Any[]>([])
const perms = ref<Record<string, Any[]>>({}) // 角色名 → 权限项
const payTerms = ref<Any[]>([])
const selUser = ref<number | null>(null)
const q = ref('')
const stFilter = ref('')
const hiRole = ref('')
const dirty = reactive<Record<string, string>>({}) // "code|role" → 新 level
const audit = ref<Any[]>([])
const auditTotal = ref(0)
const auditPage = ref(1)
const auditAction = ref('')
const auditDenied = ref(false)

const { loading, denied, reload } = usePage(async () => {
  const [u, r, pt] = await Promise.all([api('/admin/users'), api('/admin/roles'), api('/pay-terms').catch(() => [])])
  users.value = u.items; roles.value = r.items; payTerms.value = Array.isArray(pt) ? pt : pt.items || []
  const p: Record<string, Any[]> = {}
  await Promise.all(r.items.map(async (x: Any) => { p[x.name] = (await api(`/admin/roles/${x.role_id}/permissions`)).items }))
  perms.value = p
  Object.keys(dirty).forEach((k) => delete dirty[k])
  if (!selUser.value || !users.value.some((x) => x.user_id === selUser.value)) selUser.value = users.value[0]?.user_id ?? null
  await loadAudit()
})
async function loadAudit() {
  try {
    const qs = new URLSearchParams({ page: String(auditPage.value), page_size: '20' })
    if (auditAction.value) qs.set('event_type', auditAction.value)
    const a = await api(`/admin/audit-logs?${qs}`)
    audit.value = a.items; auditTotal.value = a.total; auditDenied.value = false
  } catch { auditDenied.value = true }
}
watch([auditPage, auditAction], loadAudit)

const ROLE_CLS: Record<string, string> = { 系统管理员: 'b-info', 决策人: 'b-purple', 招商: 'b-ok', 财务: 'b-warn', 物业: 'b-gray' }
const ST_CLS: Record<string, string> = { 启用: 'b-ok', 停用: 'b-gray', 锁定: 'b-bad', 待激活: 'b-info' }
const mfaOn = (u: Any) => !!u.mfa_type && !['none', '无'].includes(String(u.mfa_type))
const stale = computed(() => users.value.filter((u) => !u.last_login_at || Date.parse(String(u.last_login_at).replace(' ', 'T')) < Date.now() - 90 * 864e5).length)
const shown = computed(() => users.value.filter((u) => (!stFilter.value || u.status === stFilter.value) && (!q.value || `${u.name}${u.username}${u.phone ?? ''}`.toLowerCase().includes(q.value.toLowerCase()))))
const cur = computed(() => users.value.find((u) => u.user_id === selUser.value) ?? null)
const count = (s: string) => users.value.filter((u) => u.status === s).length
const canUser = computed(() => can('user.manage', 'full'))
const canRole = computed(() => can('role.manage', 'full'))
const canPayTerms = computed(() => can('admin.manage', 'full'))

// 付款方式字典
async function loadPayTerms() {
  const pt = await api('/pay-terms').catch(() => ({ items: [] }))
  payTerms.value = Array.isArray(pt) ? pt : pt.items || []
}
async function addPayTerms() {
  const r = await openForm({ title: '新增付款方式', sub: '录入付款方式编码与期次', submit: '创建', wide: true, fields: [
    { key: 'code', label: '付款方式编码', required: true, placeholder: '如 押一付一、押二付三' },
    { key: 'deposit_months', label: '押金月数', type: 'number', required: true, value: '3', min: 0, max: 12 },
    { key: 'cycle_months', label: '付款周期月数', type: 'number', required: true, value: '3', min: 1, max: 12 },
    { key: 'is_default', label: '设为默认', type: 'select', value: 'false', options: [{ value: 'true', label: '是' }, { value: 'false', label: '否' }] },
    { key: 'sort_order', label: '排序', type: 'number', value: '0' }] },
    (v) => api('/pay-terms', { method: 'POST', body: v }))
  if (r) { await loadPayTerms(); toast('付款方式已创建') }
}
async function editPayTerms(p: Any) {
  const r = await formAction({ title: `编辑付款方式 ${p.code}`, submit: '保存', wide: true, fields: [
    { key: 'code', label: '付款方式编码', value: p.code, required: true },
    { key: 'deposit_months', label: '押金月数', type: 'number', value: String(p.deposit_months), min: 0, max: 12 },
    { key: 'cycle_months', label: '付款周期月数', type: 'number', value: String(p.cycle_months), min: 1, max: 12 },
    { key: 'is_default', label: '设为默认', type: 'select', value: String(p.is_default), options: [{ value: 'true', label: '是' }, { value: 'false', label: '否' }] },
    { key: 'sort_order', label: '排序', type: 'number', value: String(p.sort_order) }] },
    (v) => api('/pay-terms', { method: 'PUT', body: { ...v, deposit_months: Number(v.deposit_months), cycle_months: Number(v.cycle_months), sort_order: Number(v.sort_order) } }))
  if (r) { await loadPayTerms(); toast('付款方式已更新') }
}
async function deletePayTerms(p: Any) {
  const ok = await confirmBox(`确认删除付款方式「${p.code}」？已关联合同不受影响。`)
  if (!ok) return
  await api('/pay-terms', { method: 'DELETE', body: { code: p.code } })
  await loadPayTerms()
  toast('付款方式已删除')
}

// 权限矩阵
const codes = computed(() => (perms.value[roles.value[0]?.name] ?? []).map((p) => ({ code: p.code, name: p.name, sensitive: p.sensitive, need2fa: p.need_2fa })))
const SYM: Record<string, string> = { full: '●', read: '○', none: '—' }
const COL: Record<string, string> = { full: 'var(--ok)', read: 'var(--brand)', none: '#c3cede' }
const levelOf = (code: string, role: string) => dirty[`${code}|${role}`] ?? perms.value[role]?.find((p) => p.code === code)?.level ?? 'none'
const origOf = (code: string, role: string) => perms.value[role]?.find((p) => p.code === code)?.level ?? 'none'
const NEXT: Record<string, string> = { none: 'read', read: 'full', full: 'none' }
function cycle(code: string, role: string) {
  if (!canRole.value) return
  const k = `${code}|${role}`
  const n = NEXT[levelOf(code, role)]
  if (n === origOf(code, role)) delete dirty[k]; else dirty[k] = n
}
const dirtyN = computed(() => Object.keys(dirty).length)
const refCount = (code: string) => roles.value.filter((r) => origOf(code, r.name) !== 'none').length

async function savePerms() {
  const byRole: Record<string, Any[]> = {}
  for (const [k, level] of Object.entries(dirty)) { const [code, role] = k.split('|'); (byRole[role] ??= []).push({ code, level }) }
  const n = dirtyN.value
  const ok = await formAction({ title: `保存 ${n} 项权限变更`, sub: '保存后即时生效并写入审计', submit: '确认保存', fields: [{ key: 'reason', label: '变更原因', required: true, full: true, placeholder: '如：财务需编辑收款计划' }] },
    async (v) => {
      for (const [role, items] of Object.entries(byRole)) {
        const r = roles.value.find((x) => x.name === role)
        if (r) await api(`/admin/roles/${r.role_id}/permissions`, { method: 'PUT', body: { items, reason: v.reason } })
      }
      return true
    }, `已保存 ${n} 项权限变更`)
  if (ok) await reload()
}

async function addUser() {
  const r = await formAction({ title: '新增账号', sub: '一次性口令仅显示一次；首次登录须改密', submit: '创建账号', wide: true, fields: [
    { key: 'username', label: '登录账号', required: true, placeholder: '如 zs.zhou' }, { key: 'name', label: '姓名', required: true },
    { key: 'role', label: '角色', type: 'select', required: true, options: roles.value.map((x) => ({ value: x.name, label: x.name })) },
    { key: 'data_scope', label: '数据范围', type: 'select', value: '本部门', options: ['全部', '本部门及下属', '本部门', '仅本人'].map((x) => ({ value: x, label: x })) },
    { key: 'emp_no', label: '工号' }, { key: 'dept', label: '部门' }, { key: 'post', label: '岗位', full: true }] },
    (v) => api('/admin/users', { method: 'POST', body: v }))
  if (!r) return
  await reload()
  await openForm({ title: `账号 ${r.username} 已创建`, sub: '请当面或经安全渠道转交；仅此一次显示，首次登录须修改口令', submit: '我已记录', fields: [{ key: 'pw', label: '一次性口令', value: r.temp_password, full: true }] })
}
async function setStatus(u: Any, action: 'disable' | 'enable' | 'unlock', label: string) {
  const ok = await formAction({ title: `${label}账号 ${u.username}`, submit: `确认${label}`, danger: action === 'disable', fields: [{ key: 'reason', label: '原因', required: true, full: true, placeholder: '写入审计' }] },
    (v) => api(`/admin/users/${u.user_id}/status`, { method: 'POST', body: { action, reason: v.reason } }), `已${label}：${u.username}`)
  if (ok) await reload()
}
</script>

<template>
  <div class="main">
    <div class="pagehead">
      <div><h1>系统管理</h1><div class="sub">账号 · 角色与权限 · 权限项 · 安全策略 · 变更留痕；服务端强制校验，前端隐藏仅为体验；全部变更落审计</div></div>
      <div class="acts"><button v-if="canUser" class="btn btn-p" @click="addUser">＋ 新增账号</button></div>
    </div>
    <div v-if="denied" class="denied">当前角色无权查看系统管理。</div>
    <template v-else>
      <div class="tabs">
        <span v-for="[k, n] in [['acct', '账号管理'], ['role', '角色与权限'], ['perm', '权限项'], ['policy', '登录与安全策略'], ['audit', '变更留痕'], ['payterms', '付款方式字典']]" :key="k" class="t" :class="{ on: tab === k }" @click="tab = k">{{ n }}</span>
      </div>

      <!-- 账号 -->
      <div v-show="tab === 'acct'">
        <div class="kpis">
          <div class="kpi"><div class="k">账号总数</div><div class="v">{{ users.length }}</div></div>
          <div class="kpi"><div class="k">启用 / 停用</div><div class="v">{{ count('启用') }} / {{ count('停用') }}</div></div>
          <div class="kpi"><div class="k">双因素已开启</div><div class="v">{{ users.filter(mfaOn).length }} <span style="font-size:12px;color:#8a96ad">/ {{ users.length }}</span></div></div>
          <div class="kpi"><div class="k">近 90 天未登录</div><div class="v">{{ stale }}</div></div>
        </div>
        <div class="filters">
          <input v-model="q" class="inp" style="width:220px" placeholder="搜索姓名 / 登录账号 / 手机号" />
          <div class="chiprow" style="margin-left:6px">
            <span v-for="[v, n] in [['', `全部 ${users.length}`], ['启用', `启用 ${count('启用')}`], ['待激活', `待激活 ${count('待激活')}`], ['锁定', `锁定 ${count('锁定')}`], ['停用', `停用 ${count('停用')}`]]" :key="v" class="chip" :class="{ on: stFilter === v }" style="cursor:pointer" @click="stFilter = v">{{ n }}</span>
          </div>
        </div>
        <div class="card t">
          <table class="tb">
            <thead><tr><th>工号</th><th>姓名</th><th>登录账号</th><th>部门 / 岗位</th><th>角色</th><th>数据范围</th><th>双因素</th><th>状态</th><th>最近登录</th><th>失败次数</th></tr></thead>
            <tbody>
              <tr v-for="u in shown" :key="u.user_id" class="acct-row row-click" :class="{ on: selUser === u.user_id }" @click="selUser = u.user_id">
                <td class="mono">{{ dash(u.emp_no) }}</td><td><b>{{ u.name }}</b></td><td class="mono">{{ u.username }}</td>
                <td>{{ dash(u.dept) }}<span v-if="u.post" style="color:#8a96ad;font-size:11.5px"> · {{ u.post }}</span></td>
                <td><span class="badge" :class="ROLE_CLS[u.role] ?? 'b-gray'">{{ u.role || '未分配' }}</span></td>
                <td>{{ dash(u.data_scope) }}</td><td>{{ mfaOn(u) ? u.mfa_type : '未开启' }}</td>
                <td><span class="badge" :class="ST_CLS[u.status] ?? 'b-gray'">{{ u.status }}</span></td><td class="mono">{{ dash(u.last_login_at) }}</td><td style="text-align:center;color:#8a96ad">{{ u.failed_count ?? 0 }}</td>
              </tr>
              <tr v-if="!shown.length"><td colspan="10" class="empty">{{ loading ? '载入中…' : '没有账号' }}</td></tr>
            </tbody>
          </table>
        </div>
        <div v-if="cur" class="grid2" style="margin-top:14px">
          <div class="card"><h3>账号档案</h3>
            <div class="dl" style="grid-template-columns:repeat(2,auto)">
              <span class="dt">工号</span><span class="dv">{{ dash(cur.emp_no) }}</span><span class="dt">姓名</span><span class="dv">{{ cur.name }}</span>
              <span class="dt">登录账号</span><span class="dv mono">{{ cur.username }}</span><span class="dt">手机</span><span class="dv mono">{{ dash(cur.phone) }}</span>
              <span class="dt">邮箱</span><span class="dv mono">{{ dash(cur.email) }}</span><span class="dt">部门 / 岗位</span><span class="dv">{{ dash(cur.dept) }} / {{ dash(cur.post) }}</span>
              <span class="dt">有效期至</span><span class="dv">{{ dash(cur.valid_to) }}</span>
            </div></div>
          <div class="card"><h3>角色与登录安全</h3>
            <div class="dl" style="grid-template-columns:repeat(2,auto)">
              <span class="dt">主角色</span><span class="dv">{{ dash(cur.role) }}</span><span class="dt">数据范围</span><span class="dv">{{ dash(cur.data_scope) }}</span>
              <span class="dt">下次登录强制改密</span><span class="dv">{{ cur.must_change_password ? '是' : '否' }}</span><span class="dt">双因素</span><span class="dv">{{ mfaOn(cur) ? cur.mfa_type : '未开启' }}</span>
              <span class="dt">失败次数</span><span class="dv">{{ cur.failed_count ?? 0 }}</span><span class="dt">锁定至</span><span class="dv">{{ dash(cur.locked_until) }}</span>
              <span class="dt">最近登录</span><span class="dv">{{ dash(cur.last_login_at) }}</span>
            </div>
            <div v-if="canUser" style="display:flex;gap:8px;margin-top:12px">
              <button v-if="cur.status === '锁定'" class="btn btn-p btn-s" @click="setStatus(cur, 'unlock', '解锁')">解锁</button>
              <button v-if="cur.status === '停用'" class="btn btn-p btn-s" @click="setStatus(cur, 'enable', '启用')">启用账号</button>
              <button v-else class="btn btn-w btn-s" @click="setStatus(cur, 'disable', '停用')">停用账号</button>
            </div>
          </div>
        </div>
      </div>

      <!-- 角色与权限 -->
      <div v-show="tab === 'role'">
        <div v-if="dirtyN" class="warnbar" style="margin-bottom:12px">有 {{ dirtyN }} 项权限变更未保存（保存后即时生效并写入审计）</div>
        <div class="grid2o">
          <div class="card"><h3>角色（{{ roles.length }}）</h3>
            <div style="display:flex;flex-direction:column;gap:8px">
              <div v-for="r in roles" :key="r.role_id" class="rc" :class="{ on: hiRole === r.name }" @click="hiRole = hiRole === r.name ? '' : r.name">
                <div style="display:flex;align-items:center;gap:8px"><b style="font-size:12.5px">{{ r.name }}</b><span v-if="r.is_system" class="badge b-gray">系统内置 · 不可删除</span></div>
                <div style="font-size:11px;color:#5b6673;margin-top:2px">{{ dash(r.description) }}</div>
                <div style="font-size:11px;color:#8a96ad;margin-top:3px">成员 {{ r.member_count }} 人</div>
              </div>
            </div>
          </div>
          <div class="card t">
            <table class="tb">
              <thead><tr><th>功能模块 / 权限码</th><th v-for="r in roles" :key="r.role_id" style="text-align:center">{{ r.name }}</th></tr></thead>
              <tbody>
                <tr v-for="c in codes" :key="c.code">
                  <td><b>{{ c.name }}</b><div class="mono" style="color:#8a96ad">{{ c.code }}</div></td>
                  <td v-for="r in roles" :key="r.role_id" class="perm-cell" :class="{ 'col-hi': hiRole === r.name }" :title="canRole ? '点击切换：— → ○ → ●' : '无权限修改'"
                    :style="{ textAlign: 'center', fontWeight: 700, cursor: canRole ? 'pointer' : 'default', color: COL[levelOf(c.code, r.name)], background: dirty[`${c.code}|${r.name}`] ? '#fff8e1' : '' }" @click="cycle(c.code, r.name)">{{ SYM[levelOf(c.code, r.name)] }}</td>
                </tr>
              </tbody>
            </table>
            <div style="padding:10px 14px;border-top:1px solid var(--line);display:flex;gap:8px;align-items:center;flex-wrap:wrap">
              <button class="btn btn-p" :disabled="!dirtyN || !canRole" @click="savePerms">保存变更</button>
              <button class="btn btn-o" :disabled="!dirtyN" @click="Object.keys(dirty).forEach((k) => delete dirty[k])">放弃修改</button>
              <span style="font-size:11.5px;color:#8a96ad;margin-left:auto">● 可查看并可编辑　○ 只读　— 不可见（菜单隐藏 ≠ 无权限，接口仍会被服务端拦截）</span>
            </div>
          </div>
        </div>
      </div>

      <!-- 权限项 -->
      <div v-show="tab === 'perm'" class="card t">
        <table class="tb">
          <thead><tr><th>权限码</th><th>权限项</th><th style="text-align:center">敏感度</th><th style="text-align:center">二次验证</th><th style="text-align:center">引用角色</th></tr></thead>
          <tbody>
            <tr v-for="c in codes" :key="c.code"><td class="mono">{{ c.code }}</td><td>{{ c.name }}</td>
              <td style="text-align:center"><span class="badge" :class="c.sensitive ? 'b-warn' : 'b-gray'">{{ c.sensitive ? '敏感' : '普通' }}</span></td>
              <td style="text-align:center"><span class="badge b-gray">{{ c.need2fa ? '是' : '否' }}</span></td><td style="text-align:center">{{ refCount(c.code) }} 个角色</td></tr>
          </tbody>
        </table>
      </div>

      <!-- 策略（只读） -->
      <div v-show="tab === 'policy'" class="card">
        <h3>当前生效策略（只读）</h3>
        <table class="tb"><tbody>
          <tr><td><b>口令</b></td><td>至少 8 位，须含字母与数字；口令以 bcrypt 存储</td></tr>
          <tr><td><b>首次登录</b></td><td>新建账号 / 初始管理员须先修改口令（服务端强制）</td></tr>
          <tr><td><b>失败锁定</b></td><td>连续失败 5 次锁定 15 分钟，全程留痕</td></tr>
          <tr><td><b>会话</b></td><td>12 小时有效，可吊销；停用账号立即踢出全部会话</td></tr>
          <tr><td><b>登录限流</b></td><td>同一 IP 20 次 / 分钟（网关另有限流）</td></tr>
        </tbody></table>
        <div style="font-size:11.5px;color:#8a96ad;margin-top:10px">策略项的在线修改（含双人复核）、IP 白名单、双因素 TOTP 校验尚未实现。</div>
      </div>

      <!-- 付款方式字典 -->
      <div v-show="tab === 'payterms'">
        <div class="pagehead" style="margin:0 0 14px 0">
          <div><h3 style="margin:0">付款方式字典</h3><div class="sub">新建合同时第 4 步「租金与优惠」的下拉选项来源；自动计算押金金额</div></div>
          <div class="acts"><button v-if="canPayTerms" class="btn btn-p" @click="addPayTerms">＋ 新增付款方式</button></div>
        </div>
        <div class="card t">
          <table class="tb">
            <thead><tr><th>付款方式编码</th><th class="num">押金月数</th><th class="num">付款周期月数</th><th style="text-align:center">默认</th><th style="text-align:center">排序</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="p in payTerms" :key="p.code">
                <td class="mono"><b>{{ p.code }}</b></td>
                <td class="num">{{ p.deposit_months }}</td>
                <td class="num">{{ p.cycle_months }}</td>
                <td style="text-align:center"><span v-if="p.is_default" class="badge b-ok">是</span><template v-else>—</template></td>
                <td style="text-align:center">{{ p.sort_order }}</td>
                <td class="op">
                  <button v-if="canPayTerms" class="btn btn-o btn-s" @click="editPayTerms(p)">编辑</button>
                  <button v-if="canPayTerms" class="btn btn-w btn-s" @click="deletePayTerms(p)">删除</button>
                </td>
              </tr>
              <tr v-if="!payTerms.length"><td colspan="6" class="empty">暂无付款方式</td></tr>
            </tbody>
          </table>
        </div>
        <div style="font-size:11.5px;color:#8a96ad;margin-top:10px">默认付款方式将在新建合同时自动选中；删除仅设为无效，已关联合同不受影响。</div>
      </div>
    </template>
  </div>
</template>
