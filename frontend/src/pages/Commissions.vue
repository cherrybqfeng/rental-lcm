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
const canAct = computed(() => can('receivable.manage', 'full'))
const accrued = computed(() => items.value.filter((c) => c.status !== '作废').reduce((a, c) => a + c.amount, 0))
const unpaid = computed(() => items.value.filter((c) => c.status !== '作废').reduce((a, c) => a + c.outstanding, 0))
const basisText = (c: Any) => (c.fee_type === '中介费' ? `月租金（不含税）× ${c.months ?? '—'}` : `${c.basis}（不含税）× ${c.days ?? '—'} 天`)
const act = (c: Any) => (c.status === '待确认' ? 'confirm' : ['待结算', '部分'].includes(c.status) ? 'settle' : null)

async function doAct(c: Any, a: 'confirm' | 'settle') {
  if (a === 'confirm') { if (await run(() => api(`/commissions/${encodeURIComponent(c.settle_no)}/confirm`, { method: 'POST', body: {} }), '已确认计提')) await reload(); return }
  const ok = await formAction({ title: `结算 ${c.settle_no}`, sub: `应付 ${fmtMoney(c.amount)} · 已付 ${fmtMoney(c.paid)} · 未付 ${fmtMoney(c.outstanding)}`, submit: '记录结算', fields: [
    { key: 'amount', label: '本次结算金额（元，不含税）', type: 'number', required: true, min: 0, value: c.outstanding.toFixed(2) },
    { key: 'voucher', label: '凭证号', placeholder: '付款凭证 / 流水号' }] },
    (v) => api(`/commissions/${encodeURIComponent(c.settle_no)}/settle`, { method: 'POST', body: { amount: Number(v.amount), voucher: v.voucher } }), '已记录结算')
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
  const eligible = contracts.value.filter((c) => !['draft'].includes(c.lc))
  const ok = await formAction({ title: '新建计提', sub: '一单一费；直客合同不计佣；距上份合同结束 ＞90 天须人工确认首签 / 续约', submit: '计提', fields: [
    { key: 'contract_id', label: '合同', type: 'select', required: true, full: true, options: eligible.map((c) => ({ value: c.contract_no, label: `${c.contract_no} · ${c.tenant}` })) },
    { key: 'fee_type', label: '费种', type: 'select', required: true, value: '中介费', options: [{ value: '中介费', label: '中介费' }, { value: '招商服务费', label: '招商服务费' }] },
    { key: 'first_sign_confirm', label: '首签 / 续约（距上份合同＞90 天时须选）', type: 'select', value: '', options: [{ value: '', label: '自动判定' }, { value: 'first', label: '按首签' }, { value: 'renew', label: '按续约' }] }] },
    (v) => api('/commissions', { method: 'POST', body: { contract_id: v.contract_id, fee_type: v.fee_type, ...(v.first_sign_confirm ? { first_sign_confirm: v.first_sign_confirm } : {}) } }), '已计提')
  if (ok) await reload()
}
function exportCsv() {
  downloadBlob(`佣金计提-${todayLocal()}.csv`, toCsv(['计提单', '合同', '渠道', '费种', '基数（不含税）', '金额（不含税）', '已付（不含税）', '未付（不含税）', '状态'],
    shown.value.map((c) => [c.settle_no, c.contract_id, name(c.agent_id), c.fee_type, basisText(c), c.amount, c.paid, c.outstanding, c.status])))
}
</script>

<template>
  <div class="main">
    <div class="pagehead">
      <div><h1>佣金计提</h1><div class="sub">一单一费、独立出单、不与租金账单混编 ｜ 金额均为不含税 ｜ 累计计提 {{ fmtMoney(accrued) }} · 待支付 {{ fmtMoney(unpaid) }}</div></div>
      <div class="acts">
        <button class="btn btn-o" :disabled="!shown.length" @click="exportCsv">导出 CSV</button>
        <template v-if="canAct"><button class="btn btn-o" @click="create">＋ 新建计提</button><button class="btn btn-p" @click="confirmAll">批量确认计提</button></template>
      </div>
    </div>
    <div v-if="denied" class="denied">当前角色无权查看佣金。</div>
    <template v-else>
      <div class="filters">
        <select v-model="status" class="sel"><option value="">状态：全部</option><option>待确认</option><option>待结算</option><option>部分</option><option>结清</option><option>作废</option></select>
        <select v-model="fee" class="sel"><option value="">费种：全部</option><option>中介费</option><option>招商服务费</option></select>
        <input v-model="q" class="inp" style="width:200px" placeholder="搜索合同 / 计提单 / 中介…" />
        <span style="margin-left:auto;font-size:12px;color:#8a96ad">共 {{ shown.length }} 条</span>
      </div>
      <div class="card t">
        <table class="tb">
          <thead><tr><th>计提单</th><th>合同</th><th>渠道 / 中介</th><th>费种</th><th>基数（不含税）</th><th class="num">金额（不含税）</th><th class="num">未付（不含税）</th><th>状态</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="c in pager.slice.value" :key="c.settle_no">
              <td class="mono">{{ c.settle_no }}</td>
              <td class="mono"><a class="link" @click="router.push({ name: 'contract-detail', params: { no: c.contract_id } })">{{ c.contract_id }}</a></td>
              <td>{{ name(c.agent_id) }} <span class="mono" style="color:#8a96ad">{{ c.agent_id ?? '—' }}</span></td>
              <td>{{ c.reverse_ref ? `${c.fee_type}（冲回）` : c.fee_type }}</td><td class="mono">{{ basisText(c) }}</td>
              <td class="num">{{ fmtMoney(c.amount) }}</td><td class="num">{{ fmtMoney(c.outstanding) }}</td>
              <td><span class="badge" :class="STATUS_CLS[c.status] ?? 'b-gray'">{{ c.status }}</span></td>
              <td class="op"><span v-if="canAct && act(c)" class="lnk" @click="doAct(c, act(c)!)">{{ act(c) === 'confirm' ? '确认' : '结算' }}</span></td>
            </tr>
            <tr v-if="!pager.slice.value.length"><td colspan="9" class="empty">{{ loading ? '载入中…' : '没有计提单' }}</td></tr>
          </tbody>
        </table>
        <Pager v-model:page="pager.page.value" :pages="pager.pages.value" :total="pager.total.value" />
      </div>
    </template>
  </div>
</template>
