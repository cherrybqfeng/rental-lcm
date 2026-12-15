<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '../api/client'
import Pager from '../components/Pager.vue'
import { run, usePage } from '../composables/usePage'
import { usePager } from '../composables/usePager'
import { can } from '../stores/auth'
import { confirmBox, formAction, openForm } from '../stores/dialog'
import { fmtMoney, todayLocal } from '../lib/format'
import { downloadBlob, toCsv } from '../lib/csv'
import type { Any } from '../lib/forms'

const router = useRouter()
const items = ref<Any[]>([])
const agents = ref<Any[]>([])
const contracts = ref<Any[]>([])
const status = ref('')
const fee = ref('')
const q = ref('')
const { loading, denied, reload } = usePage(async () => {
  const [c, a, k] = await Promise.all([api('/commissions?page_size=200'), api('/agents'), api('/contracts?page_size=200')])
  items.value = c.items; agents.value = a; contracts.value = k.items
})

const STATUS_CLS: Record<string, string> = { 待确认: 'b-warn', 待结算: 'b-info', 部分: 'b-warn', 结清: 'b-ok', 作废: 'b-gray' }
const name = (id: string | null) => agents.value.find((a) => a.agent_id === id)?.agent ?? (id ? id : '直客')
const shown = computed(() => items.value.filter((c) => (!status.value || c.status === status.value) && (!fee.value || c.fee_type === fee.value) && (!q.value || `${c.contract_id}${c.settle_no}${name(c.agent_id)}`.includes(q.value))))
const pager = usePager(shown, 15)
// 权限：财务可计提/确认/更正；招商只读 + 反馈金额错误
const canManage = computed(() => can('receivable.manage', 'full'))
const canFeedback = computed(() => can('commission.feedback', 'full'))
const accrued = computed(() => items.value.filter((c) => c.status !== '作废').reduce((a, c) => a + c.amount, 0))
const unpaid = computed(() => items.value.filter((c) => c.status !== '作废').reduce((a, c) => a + c.outstanding, 0))
const basisText = (c: Any) => (c.fee_type === '中介费' ? `月租金（不含税）× ${c.months ?? '—'}` : `${c.basis}（不含税）× ${c.days ?? '—'} 天`)
// 状态不变（始终在「待确认」内纠错）：待确认→确认/反馈/更正；待结算且应付未核销→撤销；部分/结清已在应付核销，不可撤回
const act = (c: Any) => (c.status === '待确认' ? 'confirm' : (c.status === '待结算' && !c.paid && !c.reverse_ref ? 'revoke' : null))
const sumBy = (k: 'amount' | 'outstanding') => shown.value.filter((c) => c.status !== '作废').reduce((a, c) => a + c[k], 0)

async function doAct(c: Any, a: 'confirm' | 'revoke') {
  const label = a === 'confirm' ? '已确认计提' : '已撤销确认'
  if (await run(() => api(`/commissions/${encodeURIComponent(c.settle_no)}/${a}`, { method: 'POST', body: {} }), label)) await reload()
}
// 招商反馈金额错误：原因必填，状态不变，仅记录异议原因 + 操作人
async function feedback(c: Any) {
  const ok = await formAction({
    title: `反馈金额错误 · ${c.settle_no}`, titleNoWrap: true,
    sub: `${c.contract_id} · ${c.fee_type} · 当前金额 ${fmtMoney(c.amount)}${c.dispute_reason ? ` ｜ 原异议：${c.dispute_reason}` : ''}`,
    submit: '提交反馈',
    fields: [{ key: 'reason', label: '金额异议原因', type: 'textarea', required: true, full: true, placeholder: '如：中介费率应为 0.8 个月，原计提按 1.0 个月' }],
  }, (v: Any) => api(`/commissions/${encodeURIComponent(c.settle_no)}/feedback`, { method: 'POST', body: { reason: v.reason } }), '已反馈金额错误')
  if (ok) await reload()
}
// 财务更正金额：须先有招商异议；原因必填，金额 > 0，状态不变，留痕前后值
async function amend(c: Any) {
  const ok = await formAction({
    title: `更正金额 · ${c.settle_no}`, titleNoWrap: true,
    sub: `${c.contract_id} · ${c.fee_type} ｜ 原计提 ${fmtMoney(c.amount_original ?? c.amount)} · 现金额 ${fmtMoney(c.amount)} ｜ 招商异议：${c.dispute_reason ?? '—'}${c.dispute_by ? `（${c.dispute_by}）` : ''}`,
    submit: '确认更正',
    fields: [
      { key: 'amount', label: '更正后金额（元，不含税）', type: 'number', required: true, min: 0.01, value: String(c.amount) },
      { key: 'reason', label: '更正原因', type: 'textarea', required: true, full: true, placeholder: '如：按补充协议将费率更正为 0.8 个月' },
    ],
  }, (v: Any) => api(`/commissions/${encodeURIComponent(c.settle_no)}/amend`, { method: 'POST', body: { amount: Number(v.amount), reason: v.reason } }), '金额已更正')
  if (ok) await reload()
}
async function confirmAll() {
  const todo = shown.value.filter((c) => c.status === '待确认')
  if (!todo.length) return void (await openForm({ title: '没有待确认的计提单', fields: [], submit: '知道了' }))
  if (!(await confirmBox(`确认当前筛选下全部 ${todo.length} 张待确认计提单？`))) return
  await Promise.allSettled(todo.map((c) => api(`/commissions/${encodeURIComponent(c.settle_no)}/confirm`, { method: 'POST', body: {} })))
  await reload()
}
async function create() {
  const eligible = contracts.value.filter((c) => c.commission_eligible === true)
  const ok = await formAction({ title: '新建计提', sub: '一单一费；仅可计提「客户获客渠道绑定中介 = 合同成交渠道」的非草稿合同；距上份合同结束 ＞90 天须人工确认首签 / 续约', submit: '计提', fields: [
    { key: 'contract_id', label: '合同', type: 'select', required: true, full: true, options: eligible.length
      ? eligible.map((c) => ({ value: c.contract_no, label: `${c.contract_no} · ${c.tenant} · ${c.agent_name || c.agent_id}` }))
      : [{ value: '', label: '暂无可计提合同（须在客户档案绑定获客中介）' }] },
    { key: 'fee_type', label: '科目', type: 'select', required: true, value: '中介费', options: [{ value: '中介费', label: '中介费' }, { value: '招商服务费', label: '招商服务费' }] },
    { key: 'first_sign_confirm', label: '首签 / 续约（距上份合同＞90 天时须选）', type: 'select', value: '', options: [{ value: '', label: '自动判定' }, { value: 'first', label: '按首签' }, { value: 'renew', label: '按续约' }] }] },
    (v) => api('/commissions', { method: 'POST', body: { contract_id: v.contract_id, fee_type: v.fee_type, ...(v.first_sign_confirm ? { first_sign_confirm: v.first_sign_confirm } : {}) } }), '已计提')
  if (ok) await reload()
}
function exportCsv() {
  downloadBlob(`佣金计提-${todayLocal()}.csv`, toCsv(['计提单', '合同', '渠道', '科目', '基数（不含税）', '金额（不含税）', '已付（不含税）', '未付（不含税）', '状态'],
    shown.value.map((c) => [c.settle_no, c.contract_id, name(c.agent_id), c.fee_type, basisText(c), c.amount, c.paid, c.outstanding, c.status])))
}
</script>

<template>
  <div class="main">
    <div class="pagehead">
      <div><h1>佣金计提</h1><div class="sub">一单一费、独立出单 ｜ 仅计提客户获客渠道与合同成交渠道关联的合同 ｜ 财务计提 / 确认 / 更正金额，招商可反馈金额错误（状态保持待确认），核销在【应付台账】登记，已核销不可反馈 / 更正 / 撤销 ｜ 金额均为不含税 ｜ 累计计提 {{ fmtMoney(accrued) }} · 待支付 {{ fmtMoney(unpaid) }}</div></div>
      <div class="acts">
        <button class="btn btn-o" :disabled="!shown.length" @click="exportCsv">导出 CSV</button>
        <template v-if="canManage"><button class="btn btn-o" @click="create">＋ 新建计提</button><button class="btn btn-p" @click="confirmAll">批量确认计提</button></template>
      </div>
    </div>
    <div v-if="denied" class="denied">当前角色无权查看佣金。</div>
    <template v-else>
      <div class="filters">
        <select v-model="status" class="sel"><option value="">状态：全部</option><option>待确认</option><option>待结算</option><option>部分</option><option>结清</option><option>作废</option></select>
        <select v-model="fee" class="sel"><option value="">科目：全部</option><option>中介费</option><option>招商服务费</option></select>
        <input v-model="q" class="inp" style="width:200px" placeholder="搜索合同 / 计提单 / 中介…" />
        <span style="margin-left:auto;font-size:12px;color:#8a96ad">共 {{ shown.length }} 条</span>
      </div>
      <div class="card t">
        <div class="mx-wrap">
        <table class="tb">
          <thead><tr><th>计提单</th><th>合同</th><th>渠道 / 中介</th><th>科目</th><th>基数（不含税）</th><th class="num">金额（不含税）</th><th class="num">未付（不含税）</th><th>状态</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="c in pager.slice.value" :key="c.settle_no">
              <td class="mono">{{ c.settle_no }}</td>
              <td class="mono"><a class="link" @click="router.push({ name: 'contract-detail', params: { no: c.contract_id } })">{{ c.contract_id }}</a></td>
              <td>{{ name(c.agent_id) }} <span class="mono" style="color:#8a96ad">{{ c.agent_id ?? '—' }}</span></td>
              <td>{{ c.reverse_ref ? `${c.fee_type}（冲回）` : c.fee_type }}</td><td class="mono">{{ basisText(c) }}</td>
              <td class="num">{{ fmtMoney(c.amount) }}<div v-if="c.amount_original != null && +c.amount !== +c.amount_original" class="hint" :title="`原计提 ${fmtMoney(c.amount_original)}${c.amend_reason ? '；' + c.amend_reason : ''}${c.amend_by ? '（' + c.amend_by + '）' : ''}`">已更正 · 原 {{ fmtMoney(c.amount_original) }}</div></td>
              <td class="num">{{ fmtMoney(c.outstanding) }}</td>
              <td><span class="badge" :class="STATUS_CLS[c.status] ?? 'b-gray'">{{ c.status }}</span><span v-if="c.dispute_reason" class="badge b-bad" style="margin-left:4px" :title="`${c.dispute_by ?? ''}：${c.dispute_reason}`">金额异议</span></td>
              <td class="op">
                <template v-if="c.status === '待确认'">
                  <span v-if="canFeedback" class="lnk" @click="feedback(c)">{{ c.dispute_reason ? '修改反馈' : '反馈金额错误' }}</span>
                  <span v-if="canManage && c.dispute_reason" class="lnk" style="margin-left:8px" @click="amend(c)">更正金额</span>
                  <span v-if="canManage && act(c)" class="lnk" style="margin-left:8px" @click="doAct(c, act(c)!)">确认</span>
                  <span v-if="!canFeedback && !canManage" class="mut">—</span>
                </template>
                <template v-else>
                  <span v-if="canManage && act(c)" class="lnk" @click="doAct(c, act(c)!)">撤销</span><span v-else class="mut">—</span>
                </template>
              </td>
            </tr>
            <tr v-if="!pager.slice.value.length"><td colspan="9" class="empty">{{ loading ? '载入中…' : '没有计提单' }}</td></tr>
          </tbody>
          <tfoot>
            <tr class="sum-row">
              <td colspan="5">总计（不含税，筛选结果 {{ shown.length }} 条）</td>
              <td class="num">{{ fmtMoney(sumBy('amount')) }}</td>
              <td class="num" style="color:var(--bad)">{{ fmtMoney(sumBy('outstanding')) }}</td>
              <td colspan="2"></td>
            </tr>
          </tfoot>
        </table>
        </div>
        <Pager v-model:page="pager.page.value" :pages="pager.pages.value" :total="pager.total.value" />
      </div>
    </template>
  </div>
</template>

<style scoped>
.mx-wrap .tb{width:max-content;min-width:100%}
.mx-wrap .tb tfoot td{padding:9px 10px;border-top:1px solid var(--line);background:#f7f9fc;font-weight:700;color:#5b6673}
.hint{font-size:10px;color:var(--brand-dk,#2b6cb0);font-weight:400;white-space:nowrap}
</style>
