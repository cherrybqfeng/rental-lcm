<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '../api/client'
import Pager from '../components/Pager.vue'
import { usePage } from '../composables/usePage'
import { usePager } from '../composables/usePager'
import { can } from '../stores/auth'
import { formAction } from '../stores/dialog'
import { toCsv, downloadBlob } from '../lib/csv'
import { dash, fmtMoney, lcLabel, todayLocal } from '../lib/format'
import type { Any } from '../lib/forms'

const router = useRouter()
const items = ref<Any[]>([])
const q = ref('')
const type = ref('')
const level = ref('')
const onlyBlack = ref(false)
const selected = ref<Any | null>(null)
const detail = ref<Any | null>(null)
const contracts = ref<Any[]>([])
const agents = ref<Any[]>([])

const { loading, denied, reload } = usePage(async () => {
  const [t, a] = await Promise.all([api('/tenants?page_size=200'), api('/agents').catch(() => [])])
  items.value = t.items
  agents.value = a
})

const shown = computed(() => items.value.filter((t) => (!q.value || `${t.name}${t.contact}${t.tenant_id}${t.phone}`.includes(q.value)) && (!type.value || t.tenant_type === type.value)
  && (!level.value || t.credit_level === level.value) && (!onlyBlack.value || t.blacklist_flag)))
const pager = usePager(shown, 12)
const kpi = computed(() => ({ total: items.value.length, active: items.value.filter((t) => t.contract_count > 0).length, c: items.value.filter((t) => t.credit_level === 'C').length, owing: items.value.filter((t) => t.outstanding > 0).length }))
const canEdit = computed(() => can('contract.create', 'full'))

async function select(t: Any) {
  selected.value = t
  detail.value = await api(`/tenants/${encodeURIComponent(t.tenant_id)}`).catch(() => null)
  contracts.value = (await api(`/contracts?keyword=${encodeURIComponent(t.name)}&page_size=50`).catch(() => ({ items: [] }))).items.filter((c: Any) => c.tenant === t.name)
}
watch(items, () => { if (selected.value) { const n = items.value.find((x) => x.tenant_id === selected.value!.tenant_id); if (n) void select(n) } })

const SOURCES = ['直客', '中介', '老客户推荐', '线上', '其他']
const sourceAgentOptions = () => [
  { value: '', label: '— 不绑定中介 —' },
  ...agents.value.filter((a) => a.is_active !== false).map((a) => ({ value: a.agent_id, label: `${a.agent}（${a.agent_id}）` })),
]
function ensureSourceAgent(v: Any) {
  if (v.source_channel === '中介' && !v.source_agent_id) throw new Error('获客渠道为「中介」时，请选择具体中介')
  if (v.source_channel !== '中介') v.source_agent_id = ''
  return v
}
async function create() {
  const ok = await formAction({ title: '新增客户', sub: '公司必填信用代码；个人必填证件号（脱敏存储）', submit: '创建客户', wide: true, fields: [
    { key: 'name', label: '客户名称', required: true, full: true, placeholder: '与营业执照 / 证件一致' },
    { key: 'tenant_type', label: '客户类型', type: 'select', required: true, value: '公司', options: [{ value: '公司', label: '公司' }, { value: '个人', label: '个人' }] },
    { key: 'industry', label: '所属行业' },
    { key: 'contact', label: '主要联系人' }, { key: 'phone', label: '联系电话', required: true },
    { key: 'email', label: '电子邮箱' }, { key: 'source_channel', label: '获客渠道', type: 'select', value: '直客', options: SOURCES.map((x) => ({ value: x, label: x })) },
    { key: 'source_agent_id', label: '获客中介（渠道=中介时必选）', type: 'select', value: '', options: sourceAgentOptions(), full: true },
    { key: 'credit_code', label: '统一社会信用代码（公司必填）' }, { key: 'legal_rep', label: '法定代表人' },
    { key: 'id_type', label: '证件类型（个人）', type: 'select', value: '身份证', options: ['身份证', '护照', '港澳通行证', '台胞证', '其他'].map((x) => ({ value: x, label: x })) },
    { key: 'id_no', label: '证件号码（个人必填）' },
    { key: 'kyc_status', label: '准入结论', type: 'select', value: '未查', options: ['未查', '通过', '有条件通过', '拒绝'].map((x) => ({ value: x, label: x })) },
    { key: 'credit_level', label: '信用等级', type: 'select', value: 'B', options: ['A', 'B', 'C'].map((x) => ({ value: x, label: x })) }] },
    (v) => api('/tenants', { method: 'POST', body: ensureSourceAgent(v) }), '客户已创建')
  if (ok) await reload()
}
async function edit(t: Any) {
  const ok = await formAction({ title: `编辑客户 ${t.name}`, submit: '保存', wide: true, fields: [
    { key: 'contact', label: '主要联系人', value: t.contact ?? '' }, { key: 'phone', label: '联系电话', value: t.phone ?? '' },
    { key: 'industry', label: '所属行业', value: t.industry ?? '' }, { key: 'legal_rep', label: '法定代表人', value: t.legal_rep ?? '' },
    { key: 'source_channel', label: '获客渠道', type: 'select', value: t.source_channel ?? '直客', options: SOURCES.map((x) => ({ value: x, label: x })) },
    { key: 'source_agent_id', label: '获客中介（渠道=中介时必选）', type: 'select', value: t.source_agent_id ?? '', options: sourceAgentOptions(), full: true },
    { key: 'credit_level', label: '信用等级', type: 'select', value: t.credit_level, options: ['A', 'B', 'C'].map((x) => ({ value: x, label: x })) }] },
    (v) => api(`/tenants/${encodeURIComponent(t.tenant_id)}`, { method: 'PATCH', body: ensureSourceAgent(v) }), '已保存')
  if (ok) await reload()
}
async function editKyc(t: Any) {
  const ok = await formAction({ title: `准入结论 · ${t.name}`, titleNoWrap: true, sub: '未查 / 通过 / 有条件通过 / 拒绝；拒绝或未查将在签约时被拦截', submit: '保存',
    fields: [{ key: 'kyc_status', label: '准入结论', type: 'select', required: true, value: t.kyc_status ?? '未查', options: ['未查', '通过', '有条件通过', '拒绝'].map((x) => ({ value: x, label: x })) }] },
    (v) => api(`/tenants/${encodeURIComponent(t.tenant_id)}`, { method: 'PATCH', body: { kyc_status: v.kyc_status } }), '准入结论已更新')
  if (ok) await reload()
}
async function toggleBlack(t: Any) {
  const to = !t.blacklist_flag
  const ok = await formAction({ title: `${to ? '加入' : '移出'}黑名单 · ${t.name}`, danger: to, submit: to ? '加入黑名单' : '移出黑名单',
    sub: to ? '黑名单客户签约时将被强拦截' : '', fields: [{ key: 'reason', label: '原因', required: true, full: true }] },
    () => api(`/tenants/${encodeURIComponent(t.tenant_id)}`, { method: 'PATCH', body: { blacklist_flag: to } }), to ? '已加入黑名单' : '已移出黑名单')
  if (ok) await reload()
}
function exportCsv() {
  downloadBlob(`客户-${todayLocal()}.csv`, toCsv(['客户编号', '名称', '类型', '联系人', '电话', '等级', '准入', '合同数', '未收（不含税）', '黑名单'],
    shown.value.map((t) => [t.tenant_id, t.name, t.tenant_type, t.contact, t.phone, t.credit_level, t.kyc_status, t.contract_count, t.outstanding, t.blacklist_flag ? '是' : ''])))
}
</script>

<template>
  <div class="main">
    <div class="pagehead">
      <div><h1>客户</h1><div class="sub">{{ kpi.total }} 户 · 客户档案与合同、欠款汇总</div></div>
      <div class="acts"><button class="btn btn-o" :disabled="!shown.length" @click="exportCsv">导出 CSV</button><button v-if="can('contract.create', 'full')" class="btn btn-p" @click="create">＋ 新增客户</button></div>
    </div>
    <div v-if="denied" class="denied">当前角色无权查看客户。</div>
    <template v-else>
      <div class="kpis">
        <div class="kpi"><div class="k">客户总数</div><div class="v">{{ kpi.total }} 户</div></div>
        <div class="kpi"><div class="k">有合同客户</div><div class="v" style="color:var(--ok)">{{ kpi.active }} 户</div></div>
        <div class="kpi"><div class="k">C 级（高风险）</div><div class="v" style="color:var(--bad)">{{ kpi.c }} 户</div></div>
        <div class="kpi"><div class="k">有欠租客户</div><div class="v" style="color:var(--warn)">{{ kpi.owing }} 户</div></div>
      </div>
      <div class="filters">
        <input v-model="q" class="inp" style="width:200px" placeholder="搜索客户名称 / 联系人 / 电话…" />
        <select v-model="type" class="sel"><option value="">类型：全部</option><option>公司</option><option>个人</option></select>
        <select v-model="level" class="sel"><option value="">等级：全部</option><option>A</option><option>B</option><option>C</option></select>
        <label style="font-size:12px;color:#5b6673;display:flex;align-items:center;gap:5px"><input v-model="onlyBlack" type="checkbox" /> 仅看黑名单</label>
      </div>
      <div class="grid2o">
        <div class="card t">
          <table class="tb">
            <thead><tr><th>客户</th><th>类型</th><th>主要联系人</th><th>等级</th><th class="num">合同</th><th class="num">未收（不含税）</th></tr></thead>
            <tbody>
              <tr v-for="t in pager.slice.value" :key="t.tenant_id" class="row-click" :style="selected?.tenant_id === t.tenant_id ? 'background:#eef4ff' : ''" @click="select(t)">
                <td><b>{{ t.name }}</b> <span v-if="t.blacklist_flag" class="badge b-bad">黑名单</span><div class="mono" style="color:#8a96ad;font-size:10.5px">{{ t.tenant_id }}</div></td>
                <td>{{ t.tenant_type }}</td>
                <td>{{ t.contact || '—' }}<br /><span class="mono" style="color:#8a96ad;font-size:10.5px">{{ t.phone }}</span></td>
                <td><span class="badge" :class="{ A: 'b-ok', B: 'b-info', C: 'b-bad' }[t.credit_level as string] ?? 'b-gray'">{{ t.credit_level }}</span></td>
                <td class="num">{{ t.contract_count }}</td>
                <td class="num" :style="t.outstanding <= 0 ? 'color:var(--ok)' : t.outstanding >= 10000 ? 'color:var(--bad);font-weight:700' : 'color:var(--warn)'">{{ fmtMoney(t.outstanding) }}</td>
              </tr>
              <tr v-if="!pager.slice.value.length"><td colspan="6" class="empty">{{ loading ? '载入中…' : '没有符合条件的客户' }}</td></tr>
            </tbody>
          </table>
          <Pager v-model:page="pager.page.value" :pages="pager.pages.value" :total="pager.total.value" unit="户" />
        </div>
        <div class="card">
          <template v-if="selected && detail">
            <h3>{{ selected.name }} <span class="badge b-info">{{ selected.credit_level }} 级</span></h3>
            <div class="dl dl-fixed">
              <span class="dt">客户编号</span><span class="dv mono">{{ detail.tenant_id }}</span><span></span>
              <span class="dt">类型 / 证件</span><span class="dv mono">{{ detail.tenant_type }} · {{ detail.credit_code || detail.id_no || '—' }}</span><span></span>
              <span class="dt">法定代表人</span><span class="dv">{{ dash(detail.legal_rep) }}</span><span></span>
              <span class="dt">行业</span><span class="dv">{{ dash(detail.industry) }}</span><span></span>
              <span class="dt">准入结论</span><span class="dv">{{ detail.kyc_status }}</span><span class="badge" :class="detail.blacklist_flag ? 'b-bad' : 'b-ok'">{{ detail.blacklist_flag ? '黑名单' : '正常' }}</span>
              <span class="dt">获客渠道</span><span class="dv">{{ dash(detail.source_channel) }}<span v-if="detail.source_agent_name" class="mono" style="color:#8a96ad;font-size:11px"> · {{ detail.source_agent_name }}（{{ detail.source_agent_id }}）</span></span><span></span>
              <span class="dt">首次签约日</span><span class="dv mono">{{ dash(detail.first_sign_date) }}</span><span></span>
            </div>
            <div v-if="canEdit" style="display:flex;gap:8px;margin-top:12px"><button class="btn btn-o btn-s" @click="edit(selected)">编辑</button><button class="btn btn-o btn-s" @click="editKyc(selected)">准入结论</button><button class="btn btn-o btn-s" @click="toggleBlack(selected)">{{ selected.blacklist_flag ? '移出黑名单' : '加入黑名单' }}</button></div>
            <div style="border-top:1px dashed var(--line);margin:12px 0"></div>
            <h4 style="margin:0 0 6px">联系人</h4>
            <table class="tb tb-left"><thead><tr><th>姓名</th><th>角色</th><th>电话</th></tr></thead>
              <tbody><tr v-for="(ct, i) in detail.contacts" :key="i"><td>{{ ct.name }}</td><td>{{ ct.role }}</td><td class="mono">{{ ct.phone }}</td></tr>
                <tr v-if="!detail.contacts.length"><td colspan="3" class="empty">{{ selected.contact ? `${selected.contact} ${selected.phone}` : '暂无联系人' }}</td></tr></tbody></table>
            <h4 style="margin:14px 0 6px">合同</h4>
            <table class="tb tb-left"><thead><tr><th>合同号</th><th>房号</th><th class="num">月租金（不含税）</th><th>状态</th></tr></thead>
              <tbody><tr v-for="c in contracts" :key="c.contract_no" class="row-click" @click="router.push({ name: 'contract-detail', params: { no: c.contract_no } })">
                <td class="mono">{{ c.contract_no }}</td><td class="mono">{{ c.unit_summary }}</td><td class="num">{{ fmtMoney(c.monthly_rent) }}</td><td><span class="badge" :class="lcLabel(c.lc)[1]">{{ lcLabel(c.lc)[0] }}</span></td></tr>
                <tr v-if="!contracts.length"><td colspan="4" class="empty">暂无合同</td></tr></tbody></table>
          </template>
          <div v-else class="empty">点击左侧客户查看档案、联系人与合同</div>
        </div>
      </div>
    </template>
  </div>
</template>

<style scoped>
/* 两栏按固定比例分配，禁止 fr 列被切换客户时的长内容撑开重算 */
.grid2o{grid-template-columns:minmax(0,1.05fr) minmax(0,.95fr)}
/* 详情字段：固定列宽，值列可收缩且左对齐，切换客户不左右平移 */
.dl-fixed{grid-template-columns:84px minmax(0,1fr) 72px}
.dl-fixed .dv{min-width:0;overflow-wrap:anywhere}
/* 详情卡片内的表格：固定布局 + 内容左对齐（含金额列） */
.tb-left{table-layout:fixed}
.tb-left th,.tb-left td{text-align:left;white-space:normal;overflow-wrap:anywhere}
.tb-left .num{text-align:left}
</style>
