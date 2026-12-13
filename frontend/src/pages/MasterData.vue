<script setup lang="ts">
import { computed, ref } from 'vue'
import { api } from '../api/client'
import { run, usePage } from '../composables/usePage'
import { can } from '../stores/auth'
import { confirmBox, formAction } from '../stores/dialog'
import { dash } from '../lib/format'
import type { Any, Field } from '../lib/forms'

const tab = ref('entity')
const entities = ref<Any[]>([])
const accounts = ref<Any[]>([])
const rates = ref<Any[]>([])
const payTerms = ref<Any[]>([])

const { loading, denied, reload } = usePage(async () => {
  const [e, a, t, pt] = await Promise.all([api('/entities'), api('/bank-accounts'), api('/tax-rates'), api('/pay-terms')])
  entities.value = e.items; accounts.value = a.items; rates.value = t.items; payTerms.value = pt.items
})

const writable = computed(() => can('master.manage', 'full'))
const entityOpts = computed(() => entities.value.filter((e) => e.is_valid).map((e) => ({ value: String(e.id), label: e.legal_entity })))
const allEntityOpts = computed(() => entities.value.map((e) => ({ value: String(e.id), label: e.legal_entity + (e.is_valid ? '' : '（已停用）') })))

const ENTITY_FIELDS = (e?: Any): Field[] => [
  { key: 'credit_code', label: '统一社会信用代码', value: e?.credit_code ?? '', required: true, full: true, disabled: !!e, maxLength: 18 },
  { key: 'legal_entity', label: '主体名称', value: e?.legal_entity ?? '', required: true, full: true },
  { key: 'tax_point', label: '默认税率（%，如 6）', type: 'number', min: 0, value: String(e?.tax_point ?? 0) },
  { key: 'is_valid', label: '状态', type: 'select', value: e ? (e.is_valid ? 'true' : 'false') : 'true', options: [{ value: 'true', label: '启用' }, { value: 'false', label: '停用' }] },
  { key: 'reason', label: '变更原因', value: '', full: true, placeholder: '如：主体新增 / 名称变更 / 停用' },
]

async function addEntity() {
  const ok = await formAction({ title: '新增合作主体', submit: '创建', fields: ENTITY_FIELDS() },
    (v) => api('/entities', { method: 'POST', body: { credit_code: v.credit_code, legal_entity: v.legal_entity,
      tax_point: Number(v.tax_point), is_valid: v.is_valid === 'true', reason: v.reason } }), '合作主体已创建')
  if (ok) await reload()
}
async function editEntity(e: Any) {
  const ok = await formAction({ title: `编辑合作主体 · ${e.legal_entity}`, submit: '保存', fields: ENTITY_FIELDS(e) },
    (v) => api(`/entities/${e.id}`, { method: 'PUT', body: { legal_entity: v.legal_entity, tax_point: Number(v.tax_point),
      is_valid: v.is_valid === 'true', reason: v.reason } }), '已保存')
  if (ok) await reload()
}
async function toggleEntity(e: Any, valid: boolean) {
  if (!(await confirmBox(`确认${valid ? '启用' : '停用'}合作主体「${e.legal_entity}」？停用后不可被新合同选择，历史合同与账单不受影响。`))) return
  if (await run(() => api(`/entities/${e.id}`, { method: 'PUT', body: { is_valid: valid, reason: valid ? '重新启用' : '停用' } }), valid ? '已启用' : '已停用')) await reload()
}

const ACCOUNT_FIELDS = (a?: Any): Field[] => [
  { key: 'entity_id', label: '所属合作主体', type: 'select', required: true, value: a ? String(a.entity_id) : '', options: a ? allEntityOpts.value : entityOpts.value },
  { key: 'bank', label: '开户行', value: a?.bank ?? '', required: true },
  { key: 'account_name', label: '账户名称（须与主体一致）', value: a?.account_name ?? a?.entity_name ?? '', required: true },
  { key: 'bank_account', label: '收款账号全文', value: '', required: !a, full: true, placeholder: a ? `已存 **** ${a.account_tail}，留空不改` : '仅系统内保存，列表只显示末 4 位' },
  { key: 'is_default', label: '默认账号', type: 'select', value: a ? (a.is_default ? 'true' : 'false') : 'false', options: [{ value: 'false', label: '否' }, { value: 'true', label: '是' }] },
  { key: 'is_valid', label: '状态', type: 'select', value: a ? (a.is_valid ? 'true' : 'false') : 'true', options: [{ value: 'true', label: '启用' }, { value: 'false', label: '停用' }] },
  { key: 'reason', label: '变更原因', value: '', full: true },
]
async function addAccount() {
  if (!entityOpts.value.length) { await confirmBox('请先在「合作主体」页签新增并启用一个主体'); return }
  const ok = await formAction({ title: '新增收款账号', submit: '创建', fields: ACCOUNT_FIELDS() },
    (v) => api('/bank-accounts', { method: 'POST', body: { entity_id: Number(v.entity_id), bank: v.bank, account_name: v.account_name,
      bank_account: v.bank_account, is_default: v.is_default === 'true', is_valid: v.is_valid === 'true' } }), '收款账号已创建')
  if (ok) await reload()
}
async function editAccount(a: Any) {
  const ok = await formAction({ title: `编辑收款账号 · ${a.bank} ${a.account_no}`, submit: '保存', fields: ACCOUNT_FIELDS(a) },
    (v) => { const body: Any = { entity_id: Number(v.entity_id), bank: v.bank, account_name: v.account_name,
      is_default: v.is_default === 'true', is_valid: v.is_valid === 'true', reason: v.reason }
      if (v.bank_account) body.bank_account = v.bank_account
      return api(`/bank-accounts/${a.id}`, { method: 'PUT', body }) }, '已保存')
  if (ok) await reload()
}
async function toggleAccount(a: Any, valid: boolean) {
  if (!(await confirmBox(`确认${valid ? '启用' : '停用'}该收款账号？停用后不可被新合同选择。`))) return
  if (await run(() => api(`/bank-accounts/${a.id}`, { method: 'PUT', body: { is_valid: valid, reason: valid ? '重新启用' : '停用' } }), valid ? '已启用' : '已停用')) await reload()
}

const RATE_FIELDS = (t?: Any): Field[] => [
  { key: 'code', label: '编码', value: t?.code ?? '', required: true, disabled: !!t, placeholder: '如 T6' },
  { key: 'label', label: '名称', value: t?.label ?? '', required: true },
  { key: 'rate', label: '税率（%，如 6）', type: 'number', required: true, min: 0, value: String(t?.rate ?? 0) },
  { key: 'description', label: '说明', value: t?.description ?? '', full: true },
  { key: 'sort_order', label: '排序', type: 'number', min: 0, value: String(t?.sort_order ?? 0) },
  { key: 'is_valid', label: '状态', type: 'select', value: t ? (t.is_valid ? 'true' : 'false') : 'true', options: [{ value: 'true', label: '启用' }, { value: 'false', label: '停用' }] },
  { key: 'reason', label: '变更原因', value: '', full: true },
]
async function addRate() {
  const ok = await formAction({ title: '新增税率', submit: '创建', fields: RATE_FIELDS() },
    (v) => api('/tax-rates', { method: 'POST', body: { code: v.code, label: v.label, rate: Number(v.rate),
      description: v.description, sort_order: Number(v.sort_order), is_valid: v.is_valid === 'true' } }), '税率已创建')
  if (ok) await reload()
}
async function editRate(t: Any) {
  const ok = await formAction({ title: `编辑税率 · ${t.label}`, submit: '保存', fields: RATE_FIELDS(t) },
    (v) => api(`/tax-rates/${t.id}`, { method: 'PUT', body: { label: v.label, rate: Number(v.rate), description: v.description,
      sort_order: Number(v.sort_order), is_valid: v.is_valid === 'true', reason: v.reason } }), '已保存')
  if (ok) await reload()
}
async function toggleRate(t: Any, valid: boolean) {
  if (!(await confirmBox(`确认${valid ? '启用' : '停用'}税率「${t.label}」？停用后不可被新合同选择。`))) return
  if (await run(() => api(`/tax-rates/${t.id}`, { method: 'PUT', body: { is_valid: valid, reason: valid ? '重新启用' : '停用' } }), valid ? '已启用' : '已停用')) await reload()
}

const PAY_TERM_FIELDS = (p?: Any): Field[] => [
  { key: 'code', label: '付款方式', value: p?.code ?? '', required: true, disabled: !!p, placeholder: '如：押一付一' },
  { key: 'deposit_months', label: '押金月数（0–6）', type: 'number', required: true, min: 0, value: String(p?.deposit_months ?? 1) },
  { key: 'cycle_months', label: '付款周期（1–12 月）', type: 'number', required: true, min: 1, value: String(p?.cycle_months ?? 1) },
  { key: 'description', label: '说明', value: p?.description ?? '', full: true },
  { key: 'sort_order', label: '排序', type: 'number', min: 0, value: String(p?.sort_order ?? 0) },
  { key: 'is_active', label: '状态', type: 'select', value: p ? (p.is_active ? 'true' : 'false') : 'true', options: [{ value: 'true', label: '启用' }, { value: 'false', label: '停用' }] },
  { key: 'reason', label: '变更原因', value: '', full: true, placeholder: '写入审计' },
]
async function addPayTerm() {
  const ok = await formAction({ title: '新增付款方式', sub: '编码须与押付月数一致，如「押三付三」对应押 3 付 3', submit: '创建', fields: PAY_TERM_FIELDS() },
    (v) => api('/pay-terms', { method: 'POST', body: { code: v.code, deposit_months: Number(v.deposit_months),
      cycle_months: Number(v.cycle_months), description: v.description, sort_order: Number(v.sort_order),
      is_active: v.is_active === 'true', reason: v.reason } }), '付款方式已创建')
  if (ok) await reload()
}
async function editPayTerm(p: Any) {
  const ok = await formAction({ title: `编辑付款方式 · ${p.code}`, submit: '保存', fields: PAY_TERM_FIELDS(p) },
    (v) => api('/pay-terms', { method: 'PUT', body: { id: p.id, deposit_months: Number(v.deposit_months),
      cycle_months: Number(v.cycle_months), description: v.description, sort_order: Number(v.sort_order),
      is_active: v.is_active === 'true', reason: v.reason } }), '已保存')
  if (ok) await reload()
}
async function togglePayTerm(p: Any, active: boolean) {
  if (!(await confirmBox(`确认${active ? '启用' : '停用'}付款方式「${p.code}」？停用后新建合同不可选择，历史合同不受影响。`))) return
  if (await run(() => api('/pay-terms', { method: 'PUT', body: { id: p.id, is_active: active, reason: active ? '重新启用' : '停用' } }), active ? '已启用' : '已停用')) await reload()
}

</script>

<template>
  <div class="main">
    <div class="pagehead">
      <div><h1>基础数据</h1><div class="sub">合作主体 · 收款账号 · 税率字典 · 付款方式 ｜ 均可新增 / 编辑 / 停用，不提供删除 ｜ 付款方式驱动新建合同押金计算与收款计划，停用后不可被新合同选择，历史合同与账单快照不追溯</div></div>
    </div>
    <div v-if="denied" class="denied">当前角色无权查看基础数据。</div>
    <template v-else>
      <div class="tabs">
        <span v-for="[k, n] in [['entity', '合作主体'], ['account', '收款账号'], ['rate', '税率字典'], ['payterm', '付款方式']]" :key="k" class="t" :class="{ on: tab === k }" @click="tab = k">{{ n }}</span>
      </div>

      <div v-show="tab === 'entity'" class="card t">
        <div style="padding:12px 16px;border-bottom:1px solid var(--line);display:flex;align-items:center">
          <span style="font-size:13.5px;font-weight:700">合作主体（{{ entities.length }}）</span>
          <button v-if="writable" class="btn btn-p btn-s" style="margin-left:auto" @click="addEntity">＋ 新增主体</button>
        </div>
        <table class="tb">
          <thead><tr><th>统一社会信用代码</th><th>主体名称</th><th class="num">默认税率</th><th>状态</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="e in entities" :key="e.id">
              <td class="mono">{{ e.credit_code }}</td><td><b>{{ e.legal_entity }}</b></td>
              <td class="num mono">{{ e.tax_point }}%</td>
              <td><span class="badge" :class="e.is_valid ? 'b-ok' : 'b-gray'">{{ e.is_valid ? '启用' : '已停用' }}</span></td>
              <td class="op">
                <template v-if="writable">
                  <span class="lnk" @click="editEntity(e)">编辑</span>
                  <span v-if="e.is_valid" class="lnk" @click="toggleEntity(e, false)">停用</span>
                  <span v-else class="lnk" @click="toggleEntity(e, true)">启用</span>
                </template><template v-else>—</template>
              </td>
            </tr>
            <tr v-if="!entities.length"><td colspan="5" class="empty">{{ loading ? '载入中…' : '暂无合作主体' }}</td></tr>
          </tbody>
        </table>
      </div>

      <div v-show="tab === 'account'" class="card t">
        <div style="padding:12px 16px;border-bottom:1px solid var(--line);display:flex;align-items:center">
          <span style="font-size:13.5px;font-weight:700">收款账号（{{ accounts.length }}）</span>
          <button v-if="writable" class="btn btn-p btn-s" style="margin-left:auto" @click="addAccount">＋ 新增账号</button>
        </div>
        <table class="tb">
          <thead><tr><th>账号编号</th><th>合作主体</th><th>开户行</th><th>账号</th><th>账户名称</th><th>默认</th><th>状态</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="a in accounts" :key="a.id">
              <td class="mono">{{ a.account_id }}</td><td>{{ dash(a.entity_name) }}</td><td>{{ a.bank }}</td>
              <td class="mono">{{ a.account_no }}</td><td>{{ a.account_name }}</td>
              <td><span v-if="a.is_default" class="badge b-info">默认</span><template v-else>—</template></td>
              <td><span class="badge" :class="a.is_valid ? 'b-ok' : 'b-gray'">{{ a.is_valid ? '启用' : '已停用' }}</span></td>
              <td class="op">
                <template v-if="writable">
                  <span class="lnk" @click="editAccount(a)">编辑</span>
                  <span v-if="a.is_valid" class="lnk" @click="toggleAccount(a, false)">停用</span>
                  <span v-else class="lnk" @click="toggleAccount(a, true)">启用</span>
                </template><template v-else>—</template>
              </td>
            </tr>
            <tr v-if="!accounts.length"><td colspan="8" class="empty">{{ loading ? '载入中…' : '暂无收款账号' }}</td></tr>
          </tbody>
        </table>
      </div>

      <div v-show="tab === 'rate'" class="card t">
        <div style="padding:12px 16px;border-bottom:1px solid var(--line);display:flex;align-items:center">
          <span style="font-size:13.5px;font-weight:700">税率字典（{{ rates.length }}）</span>
          <button v-if="writable" class="btn btn-p btn-s" style="margin-left:auto" @click="addRate">＋ 新增税率</button>
        </div>
        <table class="tb">
          <thead><tr><th>编码</th><th>名称</th><th class="num">税率</th><th>说明</th><th>状态</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="t in rates" :key="t.id">
              <td class="mono">{{ t.code }}</td><td>{{ t.label }}</td><td class="num mono">{{ t.rate }}%</td><td>{{ dash(t.description) }}</td>
              <td><span class="badge" :class="t.is_valid ? 'b-ok' : 'b-gray'">{{ t.is_valid ? '启用' : '已停用' }}</span></td>
              <td class="op">
                <template v-if="writable">
                  <span class="lnk" @click="editRate(t)">编辑</span>
                  <span v-if="t.is_valid" class="lnk" @click="toggleRate(t, false)">停用</span>
                  <span v-else class="lnk" @click="toggleRate(t, true)">启用</span>
                </template><template v-else>—</template>
              </td>
            </tr>
            <tr v-if="!rates.length"><td colspan="6" class="empty">{{ loading ? '载入中…' : '暂无税率，可点右上角新增常用税率' }}</td></tr>
          </tbody>
        </table>
      </div>

      <div v-show="tab === 'payterm'" class="card t">
        <div style="padding:12px 16px;border-bottom:1px solid var(--line);display:flex;align-items:center">
          <span style="font-size:13.5px;font-weight:700">付款方式（{{ payTerms.length }}）</span>
          <button v-if="writable" class="btn btn-p btn-s" style="margin-left:auto" @click="addPayTerm">＋ 新增付款方式</button>
        </div>
        <table class="tb">
          <thead><tr><th>付款方式</th><th>押付配置</th><th class="num">排序</th><th>说明</th><th>状态</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="p in payTerms" :key="p.id">
              <td class="mono">{{ p.code }}</td><td>押 {{ p.deposit_months }} 付 {{ p.cycle_months }}</td>
              <td class="num">{{ p.sort_order }}</td><td>{{ dash(p.description) }}</td>
              <td><span class="badge" :class="p.is_active ? 'b-ok' : 'b-gray'">{{ p.is_active ? '启用' : '已停用' }}</span></td>
              <td class="op">
                <template v-if="writable">
                  <span class="lnk" @click="editPayTerm(p)">编辑</span>
                  <span v-if="p.is_active" class="lnk" @click="togglePayTerm(p, false)">停用</span>
                  <span v-else class="lnk" @click="togglePayTerm(p, true)">启用</span>
                </template><template v-else>—</template>
              </td>
            </tr>
            <tr v-if="!payTerms.length"><td colspan="6" class="empty">{{ loading ? '载入中…' : '暂无付款方式，可点右上角新增常用配置' }}</td></tr>
          </tbody>
        </table>
      </div>

    </template>
  </div>
</template>
