<script setup lang="ts">
// 系统管理：账号 · 角色与权限矩阵 · 权限项 · 登录与安全策略（只读）· 变更留痕。权限矩阵的修改须填原因，写入审计。
import { computed, reactive, ref, watch } from 'vue'
import { api } from '../api/client'
import Pager from '../components/Pager.vue'
import { usePage } from '../composables/usePage'
import { can } from '../stores/auth'
import { confirmBox, formAction, openForm } from '../stores/dialog'
import { dash } from '../lib/format'
import type { Any } from '../lib/forms'

const tab = ref('acct')
const users = ref<Any[]>([])
const roles = ref<Any[]>([])
const perms = ref<Record<string, Any[]>>({}) // 角色名 → 权限项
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
  const [u, r] = await Promise.all([api('/admin/users'), api('/admin/roles')])
  users.value = u.items; roles.value = r.items
  const p: Record<string, Any[]> = {}
  await Promise.all(r.items.map(async (x: Any) => { p[x.name] = (await api(`/admin/roles/${x.role_id}/permissions`)).items }))
  perms.value = p
  Object.keys(dirty).forEach((k) => delete dirty[k])
  if (!selUser.value || !users.value.some((x) => x.user_id === selUser.value)) selUser.value = users.value[0]?.user_id ?? null
  await loadAudit()
  await loadDictTypes()
})

// 字典管理
const dictTypes = ref<Any[]>([])
const dictItems = ref<Any[]>([])
const selType = ref<number | null>(null)
const curType = computed(() => dictTypes.value.find((x) => x.id === selType.value) ?? null)

async function loadDictTypes() {
  const res = await api('/dict-types')
  dictTypes.value = res.items
  if (!selType.value && dictTypes.value.length) selType.value = dictTypes.value[0].id
  if (selType.value) await loadDictItems()
}
async function loadDictItems() {
  if (!selType.value) { dictItems.value = []; return }
  const res = await api(`/dict-items?type_code=${encodeURIComponent(curType.value?.code ?? '')}`)
  dictItems.value = res.items
}
async function addDictType() {
  const ok = await formAction({ title: '新增字典类型', submit: '保存', fields: [
    { key: 'code', label: '编码', required: true, placeholder: '如：pay_terms' },
    { key: 'name', label: '名称', required: true, placeholder: '如：付款方式' },
    { key: 'description', label: '说明', full: true },
    { key: 'sort_order', label: '排序', type: 'number', value: '0' } ] },
    (v) => api('/dict-types', { method: 'POST', body: { ...v, sort_order: Number(v.sort_order) } }))
  if (ok) await loadDictTypes()
}
async function editDictType(row: Any) {
  const ok = await formAction({ title: '编辑字典类型', submit: '保存', fields: [
    { key: 'id', label: 'ID', type: 'number', value: String(row.id), hidden: true },
    { key: 'code', label: '编码', required: true, value: row.code },
    { key: 'name', label: '名称', required: true, value: row.name },
    { key: 'description', label: '说明', full: true, value: row.description },
    { key: 'sort_order', label: '排序', type: 'number', value: String(row.sort_order) } ] },
    (v) => api(`/dict-types/${row.id}`, { method: 'PUT', body: { ...v, sort_order: Number(v.sort_order) } }))
  if (ok) await loadDictTypes()
}
async function deleteDictType(row: Any) {
  if (!(await confirmBox(`确认删除字典类型「${row.name}」？其下所有字典项也会被删除。`))) return
  await api(`/dict-types/${row.id}`, { method: 'DELETE' })
  if (selType.value === row.id) selType.value = null
  await loadDictTypes()
}
async function addDictItem() {
  if (!selType.value) return
  const ok = await formAction({ title: '新增字典项', submit: '保存', fields: [
    { key: 'type_code', label: '字典类型', value: curType.value?.code ?? '', hidden: true },
    { key: 'code', label: '编码', required: true, placeholder: '如：押一付一' },
    { key: 'label', label: '显示文本', required: true, placeholder: '如：押一付一（押1付1）' },
    { key: 'description', label: '说明', full: true },
    { key: 'sort_order', label: '排序', type: 'number', value: '0' } ] },
    (v) => api('/dict-items', { method: 'POST', body: { ...v, sort_order: Number(v.sort_order) } }))
  if (ok) await loadDictItems()
}
async function editDictItem(row: Any) {
  const ok = await formAction({ title: '编辑字典项', submit: '保存', fields: [
    { key: 'id', label: 'ID', type: 'number', value: String(row.id), hidden: true },
    { key: 'type_code', label: '字典类型', value: curType.value?.code ?? '', hidden: true },
    { key: 'code', label: '编码', required: true, value: row.code },
    { key: 'label', label: '显示文本', required: true, value: row.label },
    { key: 'description', label: '说明', full: true, value: row.description },
    { key: 'sort_order', label: '排序', type: 'number', value: String(row.sort_order) } ] },
    (v) => api(`/dict-items/${row.id}`, { method: 'PUT', body: { ...v, sort_order: Number(v.sort_order) } }))
  if (ok) await loadDictItems()
}
async function deleteDictItem(row: Any) {
  if (!(await confirmBox(`确认删除「${row.label}」？`))) return
  await api(`/dict-items/${row.id}`, { method: 'DELETE' })
  await loadDictItems()
}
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
async function editProfile(u: Any) {
  const ok = await formAction({ title: `编辑账号档案 · ${u.username}`, sub: '登录账号与状态不在此处修改；角色变更会立即生效并写审计', submit: '保存', wide: true, fields: [
    { key: 'name', label: '姓名', required: true, value: u.name },
    { key: 'emp_no', label: '工号', value: u.emp_no ?? '' },
    { key: 'phone', label: '手机', value: u.phone ?? '' },
    { key: 'email', label: '邮箱', value: u.email ?? '' },
    { key: 'dept', label: '部门', value: u.dept ?? '' },
    { key: 'post', label: '岗位', value: u.post ?? '' },
    { key: 'role', label: '主角色', type: 'select', required: true, value: u.role, options: roles.value.map((x) => ({ value: x.name, label: x.name })) },
    { key: 'data_scope', label: '数据范围', type: 'select', value: u.data_scope ?? '本部门', options: ['全部', '本部门及下属', '本部门', '仅本人'].map((x) => ({ value: x, label: x })) },
    { key: 'valid_to', label: '有效期至', type: 'date', value: u.valid_to ?? '', placeholder: '留空表示长期有效' },
    { key: 'reason', label: '修改原因', required: true, full: true, placeholder: '写入审计' }] },
    (v) => api(`/admin/users/${u.user_id}`, { method: 'PUT', body: v }), '档案已更新')
  if (ok) await reload()
}
async function resetPassword(u: Any) {
  const r = await formAction({ title: `重置账号口令 · ${u.username}`, sub: '生成新的一次性口令：旧会话立即失效，对方下次登录须改密；仅此处显示一次', submit: '确认重置', danger: true, fields: [
    { key: 'reason', label: '原因', required: true, full: true, placeholder: '写入审计' }] },
    (v) => api(`/admin/users/${u.user_id}/password`, { method: 'POST', body: { reason: v.reason } }))
  if (!r) return
  await reload()
  await openForm({ title: `账号 ${r.username} 的口令已重置`, sub: '请当面或经安全渠道转交；仅此一次显示，首次登录须修改口令', submit: '我已记录', fields: [
    { key: 'pw', label: '新临时口令', value: r.temp_password, full: true }] })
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
        <span v-for="[k, n] in [['acct', '账号管理'], ['role', '角色与权限'], ['perm', '权限项'], ['dict', '字典'], ['policy', '登录与安全策略'], ['audit', '变更留痕']]" :key="k" class="t" :class="{ on: tab === k }" @click="tab = k">{{ n }}</span>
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
          <div class="card"><h3>账号档案<span v-if="canUser" class="lnk" style="float:right;font-size:12px;font-weight:400" @click="editProfile(cur)">编辑</span></h3>
            <div class="dl" style="grid-template-columns:repeat(2,auto)">
              <span class="dt">工号</span><span class="dv">{{ dash(cur.emp_no) }}</span><span class="dt">姓名</span><span class="dv">{{ cur.name }}</span>
              <span class="dt">登录账号</span><span class="dv mono">{{ cur.username }}</span><span class="dt">账号密码</span><span class="dv">••••••<a v-if="canUser" class="lnk" style="margin-left:8px;font-size:12px" @click="resetPassword(cur)">重置</a></span>
              <span class="dt">手机</span><span class="dv mono">{{ dash(cur.phone) }}</span><span class="dt">邮箱</span><span class="dv mono">{{ dash(cur.email) }}</span>
              <span class="dt">部门 / 岗位</span><span class="dv">{{ dash(cur.dept) }} / {{ dash(cur.post) }}</span>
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

      <!-- 字典 -->
      <div v-show="tab === 'dict'">
        <div class="grid2" style="gap:14px">
          <div class="card">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px">
              <h3>字典类型（{{ dictTypes.length }}）</h3>
              <button v-if="can('admin.manage', 'full')" class="btn btn-p btn-s" @click="addDictType">＋ 新增类型</button>
            </div>
            <table class="tb">
              <thead><tr><th>编码</th><th>名称</th><th>说明</th><th>状态</th><th>排序</th><th>操作</th></tr></thead>
              <tbody>
                <tr v-for="row in dictTypes" :key="row.id" :class="{ on: selType === row.id }" style="cursor:pointer" @click="selType = row.id; loadDictItems()">
                  <td class="mono">{{ row.code }}</td><td><b>{{ row.name }}</b></td>
                  <td>{{ dash(row.description) }}</td>
                  <td><span class="badge" :class="row.is_active ? 'b-ok' : 'b-gray'">{{ row.is_active ? '启用' : '停用' }}</span></td>
                  <td class="num">{{ row.sort_order }}</td>
                  <td class="op">
                    <span v-if="can('admin.manage', 'full')" class="lnk" @click.stop="editDictType(row)">编辑</span>
                    <span v-if="can('admin.manage', 'full')" class="lnk" style="margin-left:8px" @click.stop="deleteDictType(row)">删除</span>
                  </td>
                </tr>
                <tr v-if="!dictTypes.length"><td colspan="6" class="empty">暂无字典类型</td></tr>
              </tbody>
            </table>
          </div>
          <div class="card">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px">
              <h3>{{ curType ? curType.name : '字典项' }}（{{ dictItems.length }}）</h3>
              <button v-if="can('admin.manage', 'full') && curType" class="btn btn-p btn-s" @click="addDictItem">＋ 新增项</button>
            </div>
            <div v-if="!curType" class="empty" style="padding:30px 0;text-align:center">请先在左侧选择一个字典类型</div>
            <table v-else class="tb">
              <thead><tr><th>编码</th><th>显示文本</th><th>说明</th><th>状态</th><th>排序</th><th>操作</th></tr></thead>
              <tbody>
                <tr v-for="row in dictItems" :key="row.id">
                  <td class="mono">{{ row.code }}</td><td><b>{{ row.label }}</b></td>
                  <td>{{ dash(row.description) }}</td>
                  <td><span class="badge" :class="row.is_active ? 'b-ok' : 'b-gray'">{{ row.is_active ? '启用' : '停用' }}</span></td>
                  <td class="num">{{ row.sort_order }}</td>
                  <td class="op">
                    <span v-if="can('admin.manage', 'full')" class="lnk" @click="editDictItem(row)">编辑</span>
                    <span v-if="can('admin.manage', 'full')" class="lnk" style="margin-left:8px" @click="deleteDictItem(row)">删除</span>
                  </td>
                </tr>
                <tr v-if="!dictItems.length"><td colspan="6" class="empty">暂无字典项</td></tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <!-- 变更留痕 -->
      <div v-show="tab === 'audit'">
        <div class="filters">
          <select v-model="auditAction" class="sel" @change="auditPage = 1"><option value="">全部类型</option><option v-for="a in ['登录', '登录失败', '新建', '修改', '授权', '导出', '越权拒绝', '锁定']" :key="a">{{ a }}</option></select>
          <span style="margin-left:auto;font-size:12px;color:#8a96ad">共 {{ auditTotal }} 条 · 留痕只增不改</span>
        </div>
        <div class="card t">
          <div v-if="auditDenied" class="empty">当前角色无权查看变更留痕。</div>
          <table v-else class="tb">
            <thead><tr><th>时间</th><th>操作人</th><th>类型</th><th>对象</th><th>变更内容</th><th>来源 IP</th><th>结果</th></tr></thead>
            <tbody>
              <tr v-for="a in audit" :key="a.log_id">
                <td class="mono">{{ a.acted_at }}</td><td>{{ dash(a.actor) }}</td><td><span class="badge b-info">{{ a.action }}</span></td>
                <td>{{ `${dash(a.ref_type)} ${dash(a.ref_id)}` }}</td>
                <td>{{ [a.note, a.before_after && Object.keys(a.before_after).length ? JSON.stringify(a.before_after) : ''].filter(Boolean).join(' ') || '—' }}</td>
                <td class="mono">{{ dash(a.source_ip) }}</td><td><span class="badge" :class="a.result === '被拒' ? 'b-bad' : 'b-ok'">{{ a.result === '被拒' ? '被拒' : '成功' }}</span></td>
              </tr>
              <tr v-if="!audit.length"><td colspan="7" class="empty">没有留痕记录</td></tr>
            </tbody>
          </table>
          <Pager v-if="!auditDenied" v-model:page="auditPage" :pages="Math.max(1, Math.ceil(auditTotal / 20))" :total="auditTotal" />
        </div>
      </div>
    </template>
  </div>
</template>
