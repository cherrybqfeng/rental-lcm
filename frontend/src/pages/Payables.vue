<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { api } from '../api/client'
import Pager from '../components/Pager.vue'
import { usePage } from '../composables/usePage'
import { usePager } from '../composables/usePager'
import { can } from '../stores/auth'
import { formAction } from '../stores/dialog'
import { fmtMoney, todayLocal } from '../lib/format'
import type { Any } from '../lib/forms'

const route = useRoute()
const rows = ref<Any[]>([])
const agents = ref<Any[]>([])
const agentId = ref('')
const fee = ref('')
const status = ref('')
const year = ref('')
const month = ref('')
const q = ref(String(route.query.q ?? ''))

const { loading, denied, reload } = usePage(async () => {
  const [list, a] = await Promise.all([api('/payables?page_size=200'), api('/agents')])
  rows.value = list.items
  agents.value = a
  void maybeAutoOpen()
})

// 从佣金页「全额 / 部分核销」跳转过来时，定位到该计提单并直接打开对应模式
let autoOpenKey = ''
async function maybeAutoOpen() {
  const mode = route.query.mode
  const no = typeof route.query.q === 'string' ? route.query.q : ''
  if ((mode !== 'full' && mode !== 'partial') || !no || !rows.value.length) return
  const key = `${no}:${mode}`
  if (autoOpenKey === key) return
  const r = rows.value.find((x) => x.settle_no === no)
  if (!r || !writeable(r)) return
  autoOpenKey = key
  await writeOff(r, mode)
}

watch(() => route.query, (v) => {
  if (typeof v.q === 'string') q.value = v.q
  void maybeAutoOpen()
}, { deep: true })

const years = computed(() => Array.from(new Set(rows.value.map((r) => r.accrual_date?.slice(0, 4)).filter(Boolean))).sort())
const STATUS_CLS: Record<string, string> = {
  待确认: 'b-warn', 待核销: 'b-info', 部分核销: 'b-warn', 已核销: 'b-ok', 作废: 'b-gray', 冲回: 'b-gray',
}
const name = (id: string | null) => agents.value.find((a) => a.agent_id === id)?.agent ?? (id ?? '直客')
const shown = computed(() => rows.value.filter((r) =>
  (!agentId.value || r.agent_id === agentId.value) &&
  (!fee.value || r.fee_type === fee.value) &&
  (!status.value || r.payable_status === status.value) &&
  (!year.value || r.accrual_date?.startsWith(year.value)) &&
  (!month.value || r.accrual_date?.slice(5, 7) === month.value) &&
  (!q.value || `${r.settle_no}${r.contract_id}${r.tenant ?? ''}${name(r.agent_id)}`.includes(q.value))))

const pager = usePager(shown, 15)
const sum = (k: 'amount' | 'paid' | 'outstanding') => shown.value.reduce((a, r) => a + r[k], 0)
const pct = computed(() => (sum('amount') > 0 ? ((sum('outstanding') / sum('amount')) * 100).toFixed(1) : '0.0'))
const canAct = computed(() => can('receivable.manage', 'full'))
const writeable = (r: Any) => ['待核销', '部分核销'].includes(r.payable_status)

const filterParts = computed(() => {
  const parts: string[] = []
  if (year.value) parts.push(`${year.value} 年`)
  if (month.value) parts.push(`${month.value} 月`)
  if (agentId.value) parts.push(name(agentId.value))
  if (fee.value) parts.push(fee.value)
  if (status.value) parts.push(status.value)
  if (q.value.trim()) parts.push(`“${q.value.trim()}”`)
  return parts
})
const hasFilter = computed(() => filterParts.value.length > 0)
const filterDesc = computed(() => (hasFilter.value ? filterParts.value.join(' · ') : '全部应付单'))

async function writeOff(r: Any, mode: 'full' | 'partial') {
  const full = mode === 'full'
  const ok = await formAction({
    title: `${full ? '全额' : '部分'}核销 ${r.settle_no}`,
    sub: `应付 ${fmtMoney(r.amount)} · 已核销 ${fmtMoney(r.paid)} · 未核销 ${fmtMoney(r.outstanding)}　｜　${full
      ? '本次金额自动取未核销余额，不可修改；核销后状态为「已核销」'
      : '本次金额须大于 0 且小于未核销余额；核销后状态为「部分核销」'}`,
    submit: full ? '确认全额核销' : '确认部分核销',
    fields: [
      { key: 'amount', label: '本次核销金额（元，不含税）', type: 'number', required: true, min: 0.01,
        value: full ? r.outstanding.toFixed(2) : '', disabled: full },
      { key: 'paid_date', label: '核销日期', type: 'date', required: true, value: todayLocal() },
      { key: 'voucher', label: '付款凭证 / 流水号', placeholder: '选填' },
      { key: 'remark', label: '备注', type: 'textarea', placeholder: '选填' },
    ],
  }, (v) => api(`/payables/${encodeURIComponent(r.settle_no)}/write-off`, {
    method: 'POST',
    body: { amount: Number(v.amount), mode, paid_date: v.paid_date, voucher: v.voucher, remark: v.remark },
  }), full ? '已全额核销' : '已部分核销')
  if (ok) await reload()
}

function exportCsv() {
  const esc = (x: unknown) => `"${String(x ?? '').replace(/"/g, '""')}"`
  const csv = ['计提单,合同,客户,渠道,费种,计提日期,应付金额,已核销,未核销,状态',
    ...shown.value.map((r) => [r.settle_no, r.contract_id, r.tenant, name(r.agent_id), r.fee_type, r.accrual_date,
      r.amount, r.paid, r.outstanding, r.payable_status].map(esc).join(','))].join('\n')
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob(['\ufeff' + csv], { type: 'text/csv;charset=utf-8' }))
  a.download = `应付台账-${todayLocal()}.csv`
  a.click()
  URL.revokeObjectURL(a.href)
}
</script>

<template>
  <div class="main">
    <div class="pagehead">
      <div><h1>应付台账</h1><div class="sub">佣金计提单一单一账 · 状态：待核销 / 部分核销 / 已核销 · 操作：全额核销 / 部分核销 ｜ 计提在【佣金】完成，核销在本页登记 ｜ 金额均为不含税</div></div>
      <div class="acts"><button class="btn btn-o" :disabled="!shown.length" @click="exportCsv">导出 CSV</button></div>
    </div>
    <div v-if="denied" class="denied">当前角色无权查看应付台账。</div>
    <template v-else>
      <div class="kpis">
        <div class="kpi"><div class="k">应付合计（不含税）</div><div class="v" style="color:var(--brand-dk)">{{ fmtMoney(sum('amount')) }}</div><div class="lf" :class="{ on: hasFilter }" :title="filterDesc">{{ hasFilter ? '筛选：' : '' }}{{ filterDesc }}</div></div>
        <div class="kpi"><div class="k">已核销（不含税）</div><div class="v" style="color:var(--ok)">{{ fmtMoney(sum('paid')) }}</div><div class="lf" :class="{ on: hasFilter }" :title="filterDesc">{{ hasFilter ? '筛选：' : '' }}{{ filterDesc }}</div></div>
        <div class="kpi"><div class="k">未核销（不含税）</div><div class="v" style="color:var(--bad)">{{ fmtMoney(sum('outstanding')) }}</div><div class="lf" :class="{ on: hasFilter }" :title="filterDesc">{{ hasFilter ? '筛选：' : '' }}{{ filterDesc }}</div></div>
        <div class="kpi"><div class="k">未核销占比</div><div class="v" style="color:var(--warn)">{{ pct }}%</div><div class="lf" :class="{ on: hasFilter }" :title="filterDesc">{{ hasFilter ? '筛选：' : '' }}{{ filterDesc }}</div></div>
      </div>
      <div class="filters">
        <select v-model="year" class="sel"><option value="">年度：全部</option><option v-for="y in years" :key="y" :value="y">年度：{{ y }}</option></select>
        <select v-model="month" class="sel"><option value="">月份：全年</option><option v-for="m in 12" :key="m" :value="String(m).padStart(2, '0')">月份：{{ String(m).padStart(2, '0') }} 月</option></select>
        <select v-model="agentId" class="sel"><option value="">渠道：全部</option><option v-for="a in agents" :key="a.agent_id" :value="a.agent_id">{{ a.agent }}</option></select>
        <select v-model="fee" class="sel"><option value="">费种：全部</option><option>中介费</option><option>招商服务费</option></select>
        <select v-model="status" class="sel"><option value="">状态：全部</option><option v-for="s in Object.keys(STATUS_CLS)" :key="s">{{ s }}</option></select>
        <input v-model="q" class="inp" style="width:190px" placeholder="搜索计提单 / 合同 / 客户 / 中介…" />
        <span style="margin-left:auto;font-size:12px;color:#8a96ad">命中 {{ shown.length }} / {{ rows.length }} 行</span>
      </div>
      <div class="card t">
        <table class="tb">
          <thead><tr><th>计提单</th><th>渠道 / 中介</th><th>合同 / 客户</th><th>费种</th><th>计提日期</th><th class="num">应付（不含税）</th><th class="num">已核销</th><th class="num">未核销</th><th>状态</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="r in pager.slice.value" :key="r.settle_no">
              <td class="mono">{{ r.settle_no }}<span v-if="r.reverse_ref" style="color:#8a96ad"> · 冲回</span></td>
              <td>{{ name(r.agent_id) }} <span class="mono" style="color:#8a96ad">{{ r.agent_id ?? '—' }}</span></td>
              <td class="mono">{{ r.contract_id }} <span style="color:#8a96ad">{{ r.tenant }}</span></td>
              <td>{{ r.fee_type }}</td>
              <td class="mono">{{ r.accrual_date }}</td>
              <td class="num">{{ fmtMoney(r.amount) }}</td>
              <td class="num">{{ fmtMoney(r.paid) }}</td>
              <td class="num" :style="r.outstanding > 0 ? 'color:var(--bad);font-weight:700' : ''">{{ fmtMoney(r.outstanding) }}</td>
              <td><span class="badge" :class="STATUS_CLS[r.payable_status] ?? 'b-gray'">{{ r.payable_status }}</span></td>
              <td class="op">
                <template v-if="canAct && writeable(r)">
                  <span class="lnk" @click="writeOff(r, 'full')">全额核销</span>
                  <span v-if="r.outstanding > 0.004" class="lnk" style="margin-left:8px" @click="writeOff(r, 'partial')">部分核销</span>
                </template>
                <span v-else class="mut">—</span>
              </td>
            </tr>
            <tr v-if="!pager.slice.value.length"><td colspan="10" class="empty">{{ loading ? '载入中…' : '没有符合条件的应付单' }}</td></tr>
          </tbody>
        </table>
        <div style="display:flex;padding:9px 10px;border-top:1px solid var(--line);background:#f7f9fc;font-size:12px;font-weight:700">
          <span style="flex:1">总计（不含税，筛选结果 {{ shown.length }} 行）</span>
          <span class="num mono" style="width:120px">{{ fmtMoney(sum('amount')) }}</span>
          <span class="num mono" style="width:120px;color:var(--ok)">{{ fmtMoney(sum('paid')) }}</span>
          <span class="num mono" style="width:120px;color:var(--bad)">{{ fmtMoney(sum('outstanding')) }}</span>
        </div>
        <Pager v-model:page="pager.page.value" :pages="pager.pages.value" :total="pager.total.value" unit="行" />
      </div>
      <div class="tip">说明：状态为「待核销 / 部分核销 / 已核销」；操作分「全额核销」（金额锁定为未核销余额，核销后已核销）与「部分核销」（金额须大于 0 且小于余额，核销后仍为部分核销）。佣金页仅负责计提与人工确认；核销流水只增不改，更正需红冲。冲回单展示为负数应付，不参与核销。</div>
    </template>
  </div>
</template>

<style scoped>
.kpi .lf{font-size:10.5px;color:#8a96ad;margin-top:4px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.kpi .lf.on{color:var(--brand-dk);font-weight:600}
.mut{color:#aab4c4}
.tip{margin-top:12px;font-size:11.5px;color:#8a96ad;line-height:1.7}
</style>
