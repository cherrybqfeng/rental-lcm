<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { api } from '../api/client'
import Pager from '../components/Pager.vue'
import { usePage } from '../composables/usePage'
import { usePager } from '../composables/usePager'
import { can } from '../stores/auth'
import { fmtMoney, todayLocal } from '../lib/format'
import { writeOffBill } from '../lib/writeOff'
import type { Any } from '../lib/forms'

const route = useRoute()
const rows = ref<Any[]>([])
const agents = ref<Any[]>([])
const agentId = ref('')
const fee = ref('')
const bizType = ref('')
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

// 从佣金页「核销」跳转过来时，定位到该计提单并直接打开核销弹窗
let autoOpenKey = ''
async function maybeAutoOpen() {
  const no = typeof route.query.q === 'string' ? route.query.q : ''
  if (route.query.writeoff !== '1' || !no || !rows.value.length) return
  const key = no
  if (autoOpenKey === key) return
  const r = rows.value.find((x) => x.settle_no === no)
  if (!r || !writeable(r)) return
  autoOpenKey = key
  await writeOff(r)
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
  (!bizType.value || r.type === bizType.value) &&
  (!status.value || r.payable_status === status.value) &&
  (!year.value || r.accrual_date?.startsWith(year.value)) &&
  (!month.value || r.accrual_date?.slice(5, 7) === month.value) &&
  (!q.value || `${r.settle_no}${r.payable_no ?? ''}${r.contract_id}${r.tenant ?? ''}${name(r.agent_id)}`.includes(q.value))))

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
  if (bizType.value) parts.push(bizType.value)
  if (status.value) parts.push(status.value)
  if (q.value.trim()) parts.push(`“${q.value.trim()}”`)
  return parts
})
const hasFilter = computed(() => filterParts.value.length > 0)
const filterDesc = computed(() => (hasFilter.value ? filterParts.value.join(' · ') : '全部应付单'))

async function writeOff(r: Any) {
  const isRefund = r.refund === true
  const ok = await writeOffBill({
    ref: r.settle_no,
    outstanding: r.outstanding,
    endpoint: `/payables/${encodeURIComponent(r.settle_no)}/write-off`,
    detail: `${isRefund ? '应退' : '应付'} ${fmtMoney(r.amount)} · 已${isRefund ? '退' : '核销'} ${fmtMoney(r.paid)}`,
    dateLabel: isRefund ? '退款日期' : '核销日期',
    voucherKey: 'voucher',
    voucherLabel: '付款凭证 / 流水号',
  })
  if (ok) await reload()
}

function exportCsv() {
  const esc = (x: unknown) => `"${String(x ?? '').replace(/"/g, '""')}"`
  const csv = ['应付编号,类型,计提单,收款人,科目,计提时间,应付,已付,未付,状态',
    ...shown.value.map((r) => [r.payable_no ?? r.settle_no, r.type, r.settle_no, name(r.agent_id), r.fee_type, r.accrual_date,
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
      <div><h1>应付台账</h1><div class="sub">佣金计提单 + 押金退款单一单一账 · 状态：待核销 / 部分核销 / 已核销 · 操作：核销（金额弹窗确认，可全额 / 部分）｜ 佣金计提在【佣金】完成、押金退还在【退租】结算后自动生成 ｜ 金额均为不含税</div></div>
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
        <select v-model="bizType" class="sel"><option value="">类型：全部</option><option>佣金计提</option><option>押金退还</option></select>
        <select v-model="fee" class="sel"><option value="">科目：全部</option><option>中介费</option><option>招商服务费</option><option>押金退还</option></select>
        <select v-model="status" class="sel"><option value="">状态：全部</option><option v-for="s in Object.keys(STATUS_CLS)" :key="s">{{ s }}</option></select>
        <input v-model="q" class="inp" style="width:190px" placeholder="搜索应付编号 / 计提单 / 合同 / 客户 / 收款人…" />
        <span style="margin-left:auto;font-size:12px;color:#8a96ad">命中 {{ shown.length }} / {{ rows.length }} 行</span>
      </div>
      <div class="card t">
        <div class="mx-wrap">
        <table class="tb">
          <thead><tr><th>应付编号</th><th>类型</th><th>计提单</th><th>收款人</th><th>科目</th><th>计提时间</th><th class="num">应付</th><th class="num">已付</th><th class="num">未付</th><th>状态</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="r in pager.slice.value" :key="r.settle_no">
              <td class="mono">{{ r.payable_no ?? r.settle_no }}</td>
              <td><span class="badge" :class="r.type === '押金退还' ? 'b-info' : 'b-gray'">{{ r.type }}</span></td>
              <td class="mono">{{ r.settle_no }}<span v-if="r.reverse_ref" style="color:#8a96ad"> · 冲回</span></td>
              <td>{{ name(r.agent_id) }}</td>
              <td>{{ r.fee_type }}</td>
              <td class="mono">{{ r.accrual_date }}</td>
              <td class="num">{{ fmtMoney(r.amount) }}</td>
              <td class="num">{{ fmtMoney(r.paid) }}</td>
              <td class="num" :style="r.outstanding > 0 ? 'color:var(--bad);font-weight:700' : ''">{{ fmtMoney(r.outstanding) }}</td>
              <td><span class="badge" :class="STATUS_CLS[r.payable_status] ?? 'b-gray'">{{ r.payable_status }}</span></td>
              <td class="op">
                <span v-if="canAct && writeable(r) && r.outstanding > 0" class="lnk" @click="writeOff(r)">{{ r.refund ? '登记退款' : '核销' }}</span>
                <span v-else class="mut">—</span>
              </td>
            </tr>
            <tr v-if="!pager.slice.value.length"><td colspan="11" class="empty">{{ loading ? '载入中…' : '没有符合条件的应付单' }}</td></tr>
          </tbody>
          <tfoot>
            <tr class="sum-row">
              <td colspan="6">总计（不含税，筛选结果 {{ shown.length }} 行）</td>
              <td class="num mono">{{ fmtMoney(sum('amount')) }}</td>
              <td class="num mono" style="color:var(--ok)">{{ fmtMoney(sum('paid')) }}</td>
              <td class="num mono" style="color:var(--bad)">{{ fmtMoney(sum('outstanding')) }}</td>
              <td colspan="2"></td>
            </tr>
          </tfoot>
        </table>
        </div>
        <Pager v-model:page="pager.page.value" :pages="pager.pages.value" :total="pager.total.value" unit="行" />
      </div>
      <div class="tip">说明：类型分「佣金计提 / 押金退还」；押金退还在退租结算后按最终应退金额自动生成退款单，押金不足抵扣则生成应收补缴账单进应收台账。状态为「待核销 / 部分核销 / 已核销」；操作为「核销 / 登记退款」——弹窗预填未核销余额（确认即全额核销），金额改小则部分核销，强校验金额大于 0 且不超过该单未核销余额。核销流水只增不改，更正需红冲。冲回单展示为负数应付，不参与核销。</div>
    </template>
  </div>
</template>

<style scoped>
.kpi .lf{font-size:10.5px;color:#8a96ad;margin-top:4px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.kpi .lf.on{color:var(--brand-dk);font-weight:600}
.mut{color:#aab4c4}
.mx-wrap .tb{width:max-content;min-width:100%}
.mx-wrap .tb tfoot td{padding:9px 10px;border-top:1px solid var(--line);background:#f7f9fc;font-weight:700;color:#5b6673}
.tip{margin-top:12px;font-size:11.5px;color:#8a96ad;line-height:1.7}
</style>
