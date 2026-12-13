<script setup lang="ts">
import { computed, ref } from 'vue'
import { api } from '../api/client'
import { usePage } from '../composables/usePage'
import { can } from '../stores/auth'
import { confirmBox, formAction, toast } from '../stores/dialog'
import { errMsg } from '../lib/errors'
import { fmtMoney } from '../lib/format'
import type { Any, Field } from '../lib/forms'

const agents = ref<Any[]>([])
const comms = ref<Any[]>([])
const sel = ref<string | null>(null)
const { loading, denied, reload } = usePage(async () => {
  const [a, c] = await Promise.all([api('/agents'), api('/commissions?page_size=200')])
  agents.value = a; comms.value = c.items
})

const live = computed(() => comms.value.filter((c) => c.status !== '作废'))
const total = (id: string) => live.value.filter((c) => c.agent_id === id).reduce((a, c) => a + c.amount, 0)
const accrued = computed(() => live.value.reduce((a, c) => a + c.amount, 0))
const due = computed(() => live.value.reduce((a, c) => a + c.outstanding, 0))
const current = computed(() => agents.value.find((a) => a.agent_id === sel.value) ?? null)
const mine = computed(() => comms.value.filter((c) => c.agent_id === sel.value))

const AGENT_TYPES = ['中介机构', '个人代理', '企业服务']
const AGENT_BASE_FIELDS = (a?: Any): Field[] => [
  { key: 'agent', label: '中介名称', required: true, full: true, value: a?.agent ?? '' },
  { key: 'agent_type', label: '类型', type: 'select', required: true, value: a?.agent_type ?? '中介机构', options: AGENT_TYPES.map((x) => ({ value: x, label: x })) },
  { key: 'settle_cycle', label: '结算周期', type: 'select', value: a?.settle_cycle ?? '季结', options: ['月结', '季结', '半年结'].map((x) => ({ value: x, label: x })) },
  { key: 'protection_days', label: '保护期（天）', type: 'number', min: 0, value: String(a?.protection_days ?? 180) },
  { key: 'is_exclusive', label: '独家合作', type: 'select', value: String(a?.is_exclusive ?? false), options: [{ value: 'false', label: '否' }, { value: 'true', label: '是' }] },
]
const FEE_RULE_FIELDS = (a?: Any): Field[] => [
  { key: 'fee_months', label: '首签月数', section: '中介费规则', type: 'number', required: true, min: 0, value: String(a?.fee_rule?.months ?? '1.5') },
  { key: 'fee_renew_pct', label: '续约比例（%）', section: '中介费规则', type: 'number', min: 0, value: String(a?.fee_rule?.renew_pct ?? '50') },
  { key: 'fee_gap_days', label: '判定间隔（天）', section: '中介费规则', type: 'number', min: 0, value: String(a?.fee_rule?.gap_days ?? '90') },
  { key: 'svc_first', label: '首签天数', section: '招商服务费规则', type: 'number', min: 0, value: String(a?.agent_svc_days?.first ?? 45) },
  { key: 'svc_renew', label: '续签天数', section: '招商服务费规则', type: 'number', min: 0, value: String(a?.agent_svc_days?.renew ?? 20) },
]
const agentBody = (v: Any) => ({
  agent: v.agent, agent_type: v.agent_type, settle_cycle: v.settle_cycle,
  protection_days: Number(v.protection_days), is_exclusive: v.is_exclusive === 'true',
  ...(v.svc_first !== undefined ? { agent_svc_days: { first: Number(v.svc_first), renew: Number(v.svc_renew) } } : {}),
  ...(v.fee_months !== undefined ? { fee_rule: { months: Number(v.fee_months), renew_pct: Number(v.fee_renew_pct), gap_days: Number(v.fee_gap_days) } } : {}),
})

async function addAgent() {
  const ok = await formAction({ title: '新增中介', sub: '中介费与招商服务费规则按该中介单独配置，历史单据不追溯', submit: '创建', fields: [...AGENT_BASE_FIELDS(), ...FEE_RULE_FIELDS()] },
    (v) => api('/agents', { method: 'POST', body: agentBody(v) }), '中介已创建')
  if (ok) await reload()
}

async function editAgent() {
  const a = current.value
  if (!a) return
  const ok = await formAction({ title: `编辑 ${a.agent}`, submit: '保存', fields: AGENT_BASE_FIELDS(a) },
    (v) => api(`/agents/${a.agent_id}`, { method: 'PUT', body: agentBody(v) }), '中介资料已保存')
  if (ok) await reload()
}

async function deleteAgent() {
  const a = current.value
  if (!a) return
  if (!(await confirmBox(`确认删除中介「${a.agent}」？删除后不可恢复；已有合同或计提单的中介将被拒绝，请改用「停用合作」。`, true))) return
  try {
    await api(`/agents/${a.agent_id}`, { method: 'DELETE' })
    sel.value = null
    toast('中介已删除')
    await reload()
  } catch (e) { toast(errMsg(e)) }
}

async function toggleStatus() {
  const a = current.value
  if (!a) return
  const to = !a.is_active
  if (!(await confirmBox(`确认${to ? '启用' : '停用'}中介「${a.agent}」的合作？${to ? '' : '停用后不可用于新合同，历史合同与计提单不受影响。'}`))) return
  try {
    await api(`/agents/${a.agent_id}/status`, { method: 'PUT', body: { is_active: to } })
    toast(to ? '已启用合作' : '已停用合作')
    await reload()
  } catch (e) { toast(errMsg(e)) }
}

async function editRule() {
  const a = current.value
  if (!a) return
  const ok = await formAction({ title: `编辑 ${a.agent} 的规则`, sub: '中介费按首签月数 / 续约比例 / 判定间隔配置；招商服务费按首签 / 续签天数配置；仅影响后续计提单，历史单据不追溯', wide: true, fields: FEE_RULE_FIELDS(a), submit: '保存' },
    (v) => api(`/agents/${a.agent_id}/fee-rule`, { method: 'PUT', body: {
      fee_rule: { months: Number(v.fee_months), renew_pct: Number(v.fee_renew_pct), gap_days: Number(v.fee_gap_days) },
      agent_svc_days: { first: Number(v.svc_first), renew: Number(v.svc_renew) },
    } }), '中介费与招商服务费规则已保存')
  if (ok) await reload()
}
</script>

<template>
  <div class="main">
    <div class="pagehead">
      <div><h1>中介与规则配置</h1><div class="sub">在册 {{ agents.length }} 家 ｜ 可新增 / 编辑 / 删除 / 变更合作状态；停用后不可用于新合同，历史单据不追溯 ｜ 累计计提 {{ fmtMoney(accrued) }} · 待支付 {{ fmtMoney(due) }}</div></div>
      <div class="acts"><button v-if="can('agent.add', 'full')" class="btn btn-p" @click="addAgent">＋ 新增中介</button></div>
    </div>
    <div v-if="denied" class="denied">当前角色无权查看中介。</div>
    <template v-else>
      <div class="grid2o">
        <div class="card t">
          <table class="tb">
            <thead><tr><th>中介</th><th>类型</th><th>结算</th><th>保护期</th><th>中介费规则</th><th>合作状态</th><th class="num">累计佣金（不含税）</th></tr></thead>
            <tbody>
              <tr v-for="a in agents" :key="a.agent_id" class="row-click" :style="sel === a.agent_id ? 'background:#eef4ff' : ''" @click="sel = a.agent_id">
                <td><b>{{ a.agent }}</b><div class="mono" style="color:#8a96ad;font-size:10.5px">{{ a.agent_id }}</div></td>
                <td>{{ a.agent_type }}</td><td class="mono">{{ a.settle_cycle }}</td><td class="mono">{{ a.protection_days ? `${Math.round(a.protection_days / 30)} 个月` : '—' }}</td>
                <td class="mono">首签 {{ a.fee_rule.months }} 月 / 续约 {{ a.fee_rule.renew_pct }}%</td>
                <td><span class="badge" :class="a.is_active ? 'b-ok' : 'b-gray'">{{ a.is_active ? '合作中' : '已停用' }}</span><span v-if="a.is_exclusive" class="badge b-info" style="margin-left:4px">独家</span></td>
                <td class="num">{{ fmtMoney(total(a.agent_id)) }}</td>
              </tr>
              <tr v-if="!agents.length"><td colspan="7" class="empty">{{ loading ? '载入中…' : '暂无中介，点右上角新增' }}</td></tr>
            </tbody>
          </table>
        </div>
        <div class="card">
          <template v-if="current">
            <h3 style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap">
              <span>{{ current.agent }} <span class="mono" style="color:#8a96ad;font-size:12px">{{ current.agent_id }}</span></span>
              <span style="display:flex;gap:6px;flex-wrap:wrap">
                <button v-if="can('agent.edit', 'full')" class="btn btn-o btn-s" @click="editAgent">编辑资料</button>
                <button v-if="can('agent.edit', 'full')" class="btn btn-o btn-s" @click="editRule">编辑规则</button>
                <button v-if="can('agent.status', 'full')" class="btn btn-o btn-s" @click="toggleStatus">{{ current.is_active ? '停用合作' : '启用合作' }}</button>
                <button v-if="can('agent.delete', 'full')" class="btn btn-o btn-s" style="color:#d94b4b" @click="deleteAgent">删除</button>
              </span>
            </h3>
            <div class="dl">
              <span class="dt">合作状态</span><span class="dv">{{ current.is_active ? '合作中' : '已停用' }}<span v-if="current.is_exclusive"> · 独家合作</span></span><span></span>
              <span class="dt">类型</span><span class="dv">{{ current.agent_type }}</span><span></span>
              <span class="dt">结算周期</span><span class="dv">{{ current.settle_cycle }}</span><span></span>
              <span class="dt">保护期</span><span class="dv">{{ current.protection_days }} 天</span><span></span>
              <span class="dt">中介费规则</span><span class="dv mono">首签 {{ current.fee_rule.months }} 个月 / 续约 {{ current.fee_rule.renew_pct }}% / 判定间隔 {{ current.fee_rule.gap_days }} 天</span><span></span>
              <span class="dt">招商服务费天数</span><span class="dv mono">首签 {{ current.agent_svc_days.first }} 天 / 续约 {{ current.agent_svc_days.renew }} 天</span><span></span>
            </div>
            <h4 style="margin:14px 0 6px">计提单</h4>
            <table class="tb"><thead><tr><th>合同</th><th>费种</th><th class="num">金额（不含税）</th><th>状态</th></tr></thead>
              <tbody><tr v-for="c in mine" :key="c.settle_no"><td class="mono">{{ c.contract_id }}</td><td>{{ c.fee_type }}</td><td class="num">{{ fmtMoney(c.amount) }}</td><td><span class="badge b-info">{{ c.status }}</span></td></tr>
                <tr v-if="!mine.length"><td colspan="4" class="empty">暂无计提单</td></tr></tbody></table>
          </template>
          <div v-else class="empty">点击左侧中介查看服务费规则与计提单</div>
        </div>
      </div>
    </template>
  </div>
</template>
