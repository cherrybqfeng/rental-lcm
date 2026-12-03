<script setup lang="ts">
import { computed, ref } from 'vue'
import { api } from '../api/client'
import { usePage } from '../composables/usePage'
import { can } from '../stores/auth'
import { formAction } from '../stores/dialog'
import { fmtMoney, todayLocal } from '../lib/format'
import type { Any } from '../lib/forms'

const agents = ref<Any[]>([])
const comms = ref<Any[]>([])
const rules = ref<Any[]>([])
const sel = ref<string | null>(null)
const { loading, denied, reload } = usePage(async () => {
  const [a, c, r] = await Promise.all([api('/agents'), api('/commissions?page_size=200'), api('/agents/agency-fee-rules')])
  agents.value = a; comms.value = c.items; rules.value = r
})

const live = computed(() => comms.value.filter((c) => c.status !== '作废'))
const total = (id: string) => live.value.filter((c) => c.agent_id === id).reduce((a, c) => a + c.amount, 0)
const accrued = computed(() => live.value.reduce((a, c) => a + c.amount, 0))
const due = computed(() => live.value.reduce((a, c) => a + c.outstanding, 0))
const current = computed(() => agents.value.find((a) => a.agent_id === sel.value) ?? null)
const mine = computed(() => comms.value.filter((c) => c.agent_id === sel.value))

async function addAgent() {
  const ok = await formAction({ title: '新增中介', submit: '创建', fields: [
    { key: 'agent', label: '中介名称', required: true, full: true },
    { key: 'agent_type', label: '类型', type: 'select', required: true, value: '中介机构', options: ['中介机构', '个人代理', '企业服务'].map((x) => ({ value: x, label: x })) },
    { key: 'settle_cycle', label: '结算周期', type: 'select', value: '季结', options: ['月结', '季结', '半年结'].map((x) => ({ value: x, label: x })) },
    { key: 'protection_days', label: '保护期（天）', type: 'number', min: 0, value: '180' },
    { key: 'svc_first', label: '招商服务费天数（首签）', type: 'number', min: 0, value: '45' },
    { key: 'svc_renew', label: '招商服务费天数（续约）', type: 'number', min: 0, value: '20' },
    { key: 'is_exclusive', label: '独家合作', type: 'select', value: 'false', options: [{ value: 'false', label: '否' }, { value: 'true', label: '是' }] }] },
    (v) => api('/agents', { method: 'POST', body: { agent: v.agent, agent_type: v.agent_type, settle_cycle: v.settle_cycle, protection_days: Number(v.protection_days),
      is_exclusive: v.is_exclusive === 'true', agent_svc_days: { first: Number(v.svc_first), renew: Number(v.svc_renew) } } }), '中介已创建')
  if (ok) await reload()
}
async function addRule() {
  const cur = rules.value.find((r) => !r.effective_to)
  const ok = await formAction({ title: '新增中介费规则版本', sub: '新版本生效后，旧版本自动失效；历史单据不追溯', submit: '创建版本', fields: [
    { key: 'effective_from', label: '生效日', type: 'date', required: true, value: todayLocal() },
    { key: 'months', label: '首签月数', type: 'number', required: true, min: 0, value: cur ? String(cur.months) : '1.5' },
    { key: 'renew_pct', label: '续约比例（%）', type: 'number', min: 0, value: cur ? String(cur.renew_pct) : '50' },
    { key: 'gap_days', label: '续约判定间隔（天）', type: 'number', min: 0, value: cur ? String(cur.gap_days) : '90' }] },
    (v) => api('/agents/agency-fee-rules', { method: 'POST', body: { effective_from: v.effective_from, months: Number(v.months), renew_pct: Number(v.renew_pct), gap_days: Number(v.gap_days) } }), '规则版本已创建')
  if (ok) await reload()
}
</script>

<template>
  <div class="main">
    <div class="pagehead">
      <div><h1>中介与规则配置</h1><div class="sub">在册 {{ agents.length }} 家 ｜ 中介费为全局规则 · 招商服务费按中介单独立档 ｜ 累计计提 {{ fmtMoney(accrued) }} · 待支付 {{ fmtMoney(due) }}</div></div>
      <div class="acts"><button v-if="can('receivable.manage', 'full')" class="btn btn-p" @click="addAgent">＋ 新增中介</button></div>
    </div>
    <div v-if="denied" class="denied">当前角色无权查看中介。</div>
    <template v-else>
      <div class="grid2o">
        <div class="card t">
          <table class="tb">
            <thead><tr><th>中介</th><th>类型</th><th>结算</th><th>保护期</th><th>状态</th><th class="num">累计佣金</th></tr></thead>
            <tbody>
              <tr v-for="a in agents" :key="a.agent_id" class="row-click" :style="sel === a.agent_id ? 'background:#eef4ff' : ''" @click="sel = a.agent_id">
                <td><b>{{ a.agent }}</b><div class="mono" style="color:#8a96ad;font-size:10.5px">{{ a.agent_id }}</div></td>
                <td>{{ a.agent_type }}</td><td class="mono">{{ a.settle_cycle }}</td><td class="mono">{{ a.protection_days ? `${Math.round(a.protection_days / 30)} 个月` : '—' }}</td>
                <td><span class="badge" :class="a.is_exclusive ? 'b-info' : 'b-ok'">{{ a.is_exclusive ? '独家' : '合作中' }}</span></td>
                <td class="num">{{ fmtMoney(total(a.agent_id)) }}</td>
              </tr>
              <tr v-if="!agents.length"><td colspan="6" class="empty">{{ loading ? '载入中…' : '暂无中介，点右上角新增' }}</td></tr>
            </tbody>
          </table>
        </div>
        <div class="card">
          <template v-if="current">
            <h3>{{ current.agent }} <span class="mono" style="color:#8a96ad;font-size:12px">{{ current.agent_id }}</span></h3>
            <div class="dl">
              <span class="dt">类型</span><span class="dv">{{ current.agent_type }}</span><span></span>
              <span class="dt">结算周期</span><span class="dv">{{ current.settle_cycle }}</span><span></span>
              <span class="dt">保护期</span><span class="dv">{{ current.protection_days }} 天</span><span></span>
              <span class="dt">招商服务费天数</span><span class="dv mono">首签 {{ current.agent_svc_days.first }} 天 / 续约 {{ current.agent_svc_days.renew }} 天</span><span></span>
            </div>
            <h4 style="margin:14px 0 6px">计提单</h4>
            <table class="tb"><thead><tr><th>合同</th><th>费种</th><th class="num">金额</th><th>状态</th></tr></thead>
              <tbody><tr v-for="c in mine" :key="c.settle_no"><td class="mono">{{ c.contract_id }}</td><td>{{ c.fee_type }}</td><td class="num">{{ fmtMoney(c.amount) }}</td><td><span class="badge b-info">{{ c.status }}</span></td></tr>
                <tr v-if="!mine.length"><td colspan="4" class="empty">暂无计提单</td></tr></tbody></table>
          </template>
          <div v-else class="empty">点击左侧中介查看服务费规则与计提单</div>
        </div>
      </div>
      <div class="card t" style="margin-top:14px">
        <div style="padding:12px 16px;border-bottom:1px solid var(--line);display:flex;align-items:center"><span style="font-size:13.5px;font-weight:700">中介费规则版本（全局）</span>
          <button v-if="can('admin.manage', 'full')" class="btn btn-o btn-s" style="margin-left:auto" @click="addRule">＋ 新增版本</button></div>
        <table class="tb">
          <thead><tr><th>版本</th><th>生效区间</th><th class="num">月数</th><th class="num">续约比例</th><th class="num">续约间隔</th><th>状态</th></tr></thead>
          <tbody>
            <tr v-for="r in rules" :key="r.version_no"><td class="mono">V{{ r.version_no }}</td><td class="mono">{{ r.effective_from }} ~ {{ r.effective_to ?? '至今' }}</td>
              <td class="num">{{ Number(r.months).toFixed(1) }}</td><td class="num">{{ r.renew_pct }}%</td><td class="num">{{ r.gap_days }} 天</td>
              <td><span class="badge" :class="r.effective_to ? 'b-gray' : 'b-ok'">{{ r.effective_to ? '已失效' : '生效中' }}</span></td></tr>
            <tr v-if="!rules.length"><td colspan="6" class="empty">尚未配置中介费规则</td></tr>
          </tbody>
        </table>
      </div>
    </template>
  </div>
</template>
