<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api, apiBlob } from '../api/client'
import Pager from '../components/Pager.vue'
import PayDialog from '../components/PayDialog.vue'
import { run, usePage } from '../composables/usePage'
import { usePager } from '../composables/usePager'
import { can } from '../stores/auth'
import { billStatus, dash, fmtMoney, todayLocal } from '../lib/format'
import { downloadBlob } from '../lib/csv'
import { writeOffBill } from '../lib/writeOff'
import type { PayBill } from '../lib/payments'

const router = useRouter()
const bills = ref<PayBill[]>([])
const year = ref('')
const month = ref('')
const cat = ref('')
const status = ref('')
const entityName = ref('')
const accountTail = ref('')
const q = ref('')
const payFor = ref<string | null | undefined>(undefined)
const payMode = ref<'full' | 'partial'>('partial')
function openPay(billNo: string | null, mode: 'full' | 'partial') {
  payMode.value = mode
  payFor.value = billNo
}

// 单笔核销：弹窗确认金额（默认未收全额，可改小作部分核销），强校验不超过该笔未收余额
async function writeOff(b: PayBill) {
  const ok = await writeOffBill({
    ref: b.contract_id,
    outstanding: b.outstanding,
    endpoint: `/receivables/${encodeURIComponent(b.bill_no)}/write-off`,
    detail: `${b.cat} ${b.period_from ?? b.due_date} · 应收 ${fmtMoney(b.amount)} · 已收 ${fmtMoney(b.received)}`,
  })
  if (ok) await reload()
}

const { loading, denied, reload } = usePage(async () => { bills.value = (await api('/receivables?page_size=200')).items })

const years = computed(() => Array.from(new Set(bills.value.map((b) => b.due_date.slice(0, 4)))).sort())
const cats = computed(() => Array.from(new Set(bills.value.map((b) => b.cat))))
const entityNames = computed(() => Array.from(new Set(bills.value.map((b) => (b as any).entity_name).filter(Boolean))))
const accountTails = computed(() => Array.from(new Set(bills.value.map((b) => (b as any).account_id).filter(Boolean))))
const shown = computed(() => bills.value.filter((b) => (!year.value || b.due_date.startsWith(year.value)) && (!month.value || b.due_date.slice(5, 7) === month.value)
  && (!cat.value || b.cat === cat.value) && (!status.value || b.bill_status === status.value)
  && (!entityName.value || (b as any).entity_name === entityName.value)
  && (!accountTail.value || (b as any).account_id === accountTail.value)
  && (!q.value || `${b.tenant}${b.contract_id}${b.bill_no}${(b as any).entity_name ?? ''}`.includes(q.value))))
const pager = usePager(shown, 15)
const sum = (k: 'amount' | 'received' | 'outstanding', list = shown.value) => list.reduce((a, b) => a + b[k], 0)
const pct = computed(() => (sum('amount') > 0 ? ((sum('outstanding') / sum('amount')) * 100).toFixed(1) : '0.0'))

// KPI 卡片的筛选口径：把所有生效的筛选项拼成简短摘要，随筛选实时变化
const STATUS_LABEL: Record<string, string> = { pending: '待核销', partial: '部分核销', overdue: '逾期', paid: '已核销' }
const filterParts = computed(() => {
  const parts: string[] = []
  if (year.value) parts.push(`${year.value} 年`)
  if (month.value) parts.push(`${month.value} 月`)
  if (cat.value) parts.push(cat.value)
  if (status.value) parts.push(STATUS_LABEL[status.value] ?? status.value)
  if (entityName.value) parts.push(entityName.value)
  if (accountTail.value) parts.push(accountTail.value)
  if (q.value.trim()) parts.push(`“${q.value.trim()}”`)
  return parts
})
const hasFilter = computed(() => filterParts.value.length > 0)
const filterDesc = computed(() => hasFilter.value ? filterParts.value.join(' · ') : '全部账单')
// 账龄：逾期未收按逾期天数分桶（金额）
const aging = computed(() => {
  const overdue = shown.value.filter((b) => b.outstanding > 0 && b.overdue_days > 0)
  const bucket = (lo: number, hi: number) => overdue.filter((b) => b.overdue_days > lo && b.overdue_days <= hi).reduce((a, b) => a + b.outstanding, 0)
  const rows = [{ label: '30 天内', v: bucket(0, 30), stage: 'M1 催告' }, { label: '31–60 天', v: bucket(30, 60), stage: 'M2 约谈' },
    { label: '61–90 天', v: bucket(60, 90), stage: 'M3 法律' }, { label: '90 天以上', v: bucket(90, 99999), stage: 'M3 法律' }]
  const total = rows.reduce((a, r) => a + r.v, 0)
  return rows.map((r) => ({ ...r, pct: total ? Math.round((r.v / total) * 100) : 0 }))
})

async function exportXlsx() {
  const params = new URLSearchParams()
  if (year.value) params.set('year', year.value)
  if (entityName.value) params.set('entity_name', entityName.value)
  if (accountTail.value) params.set('account_tail', accountTail.value.split(' ').pop() ?? '')
  if (cat.value) params.set('cat', cat.value)
  const qs = params.toString()
  const blob = await run(() => apiBlob(`/exports/ledger${qs ? `?${qs}` : ''}`))
  if (blob instanceof Blob) downloadBlob(`应收台账-${hasFilter.value ? filterDesc.value.replace(/[\\/:*?"<>|]/g, '') : '全部'}-${todayLocal()}.xlsx`, blob, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
}
</script>

<template>
  <div class="main">
    <div class="pagehead">
      <div><h1>应收台账</h1><div class="sub">全户流水 · 应收 / 已收 / 未收三口径 ｜ 状态：待核销 / 部分核销 / 逾期 / 已核销 ｜ 操作：核销（单笔，金额弹窗确认，可全额 / 部分）｜ 所有金额均为不含税价格</div></div>
      <div class="acts">
        <button v-if="can('admin.manage', 'full')" class="btn btn-o" @click="router.push({ name: 'imports', query: { source: 'ledger' } })">导入收款记录</button>
        <button class="btn btn-o" @click="exportXlsx">导出 Excel</button>
        <button v-if="can('receivable.manage', 'full')" class="btn btn-p" @click="openPay(null, 'partial')">＋ 登记收款</button>
      </div>
    </div>
    <div v-if="denied" class="denied">当前角色无权查看应收台账。</div>
    <template v-else>
      <div class="kpis">
        <div class="kpi"><div class="k">应收合计（不含税）</div><div class="v" style="color:var(--brand-dk)">{{ fmtMoney(sum('amount')) }}</div><div class="lf" :class="{ on: hasFilter }" :title="filterDesc">{{ hasFilter ? '筛选：' : '' }}{{ filterDesc }}</div></div>
        <div class="kpi"><div class="k">已收合计（不含税）</div><div class="v" style="color:var(--ok)">{{ fmtMoney(sum('received')) }}</div><div class="lf" :class="{ on: hasFilter }" :title="filterDesc">{{ hasFilter ? '筛选：' : '' }}{{ filterDesc }}</div></div>
        <div class="kpi"><div class="k">未收合计（不含税）</div><div class="v" style="color:var(--bad)">{{ fmtMoney(sum('outstanding')) }}</div><div class="lf" :class="{ on: hasFilter }" :title="filterDesc">{{ hasFilter ? '筛选：' : '' }}{{ filterDesc }}</div></div>
        <div class="kpi"><div class="k">未收占比（不含税口径）</div><div class="v" style="color:var(--warn)">{{ pct }}%</div><div class="lf" :class="{ on: hasFilter }" :title="filterDesc">{{ hasFilter ? '筛选：' : '' }}{{ filterDesc }}</div></div>
      </div>
      <div class="filters">
        <select v-model="year" class="sel"><option value="">年度：全部</option><option v-for="y in years" :key="y" :value="y">年度：{{ y }}</option></select>
        <select v-model="month" class="sel"><option value="">月份：全年</option><option v-for="m in 12" :key="m" :value="String(m).padStart(2, '0')">月份：{{ String(m).padStart(2, '0') }} 月</option></select>
        <select v-model="cat" class="sel"><option value="">科目：全部</option><option v-for="c in cats" :key="c" :value="c">{{ c }}</option></select>
        <select v-model="status" class="sel"><option value="">状态：全部</option><option value="pending">待核销</option><option value="partial">部分核销</option><option value="overdue">逾期</option><option value="paid">已核销</option></select>
        <select v-model="entityName" class="sel"><option value="">主体：全部</option><option v-for="n in entityNames" :key="n" :value="n">{{ n }}</option></select>
        <select v-model="accountTail" class="sel"><option value="">收款账号：全部</option><option v-for="a in accountTails" :key="a" :value="a">{{ a }}</option></select>
        <input v-model="q" class="inp" style="width:190px" placeholder="搜索承租人 / 合同号 / 账单号 / 主体…" />
        <span style="margin-left:auto;font-size:12px;color:#8a96ad">命中 {{ shown.length }} / {{ bills.length }} 行</span>
      </div>
      <div class="card t">
        <div class="mx-wrap">
        <table class="tb">
          <thead><tr><th>应收编号</th><th>合同</th><th>承租人</th><th>合作主体</th><th>应付日</th><th>期间</th><th>科目</th><th class="num">应收（不含税）</th><th class="num">已收（不含税）</th><th class="num">未收（不含税）</th><th>状态</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="b in pager.slice.value" :key="b.bill_no">
              <td class="mono">{{ b.bill_no }}</td>
              <td class="mono"><a class="link" @click="router.push({ name: 'contract-detail', params: { no: b.contract_id } })">{{ b.contract_id }}</a></td>
              <td>{{ b.tenant }}</td>
              <td>{{ dash((b as any).entity_name) }}</td>
              <td class="mono">{{ b.due_date }}</td><td class="mono">{{ b.period_from }} ~ {{ (b as any).period_to }}</td><td>{{ b.cat }}</td>
              <td class="num">{{ fmtMoney(b.amount) }}</td><td class="num">{{ fmtMoney(b.received) }}</td>
              <td class="num" :style="b.bill_status === 'overdue' ? 'color:var(--bad);font-weight:700' : ''">{{ fmtMoney(b.outstanding) }}</td>
              <td><span class="badge" :class="billStatus(b)[1]">{{ billStatus(b)[0] }}</span></td>
              <td class="op">
                <span v-if="b.outstanding > 0 && can('receivable.manage', 'full')" class="lnk" @click="writeOff(b)">核销</span>
                <span v-else class="mut">—</span>
              </td>
            </tr>
            <tr v-if="!pager.slice.value.length"><td colspan="12" class="empty">{{ loading ? '载入中…' : '没有符合条件的账单' }}</td></tr>
          </tbody>
          <tfoot>
            <tr class="sum-row">
              <td colspan="7">总计（不含税，筛选结果 {{ shown.length }} 行）</td>
              <td class="num mono">{{ fmtMoney(sum('amount')) }}</td>
              <td class="num mono" style="color:var(--ok)">{{ fmtMoney(sum('received')) }}</td>
              <td class="num mono" style="color:var(--bad)">{{ fmtMoney(sum('outstanding')) }}</td>
              <td colspan="2"></td>
            </tr>
          </tfoot>
        </table>
        </div>
        <Pager v-model:page="pager.page.value" :pages="pager.pages.value" :total="pager.total.value" unit="行" />
      </div>
      <div class="card t" style="margin-top:14px">
        <div style="padding:12px 16px;border-bottom:1px solid var(--line);font-size:13.5px;font-weight:700">账龄分析（逾期未收，按筛选结果）</div>
        <table class="tb">
          <thead><tr><th>账龄</th><th class="num">未收金额（不含税）</th><th class="num">占比</th><th>催收阶段</th></tr></thead>
          <tbody><tr v-for="a in aging" :key="a.label"><td>{{ a.label }}</td><td class="num">{{ fmtMoney(a.v) }}</td><td class="num">{{ a.pct }}%</td><td><span class="badge" :class="a.stage.startsWith('M1') ? 'b-warn' : 'b-bad'">{{ a.stage }}</span></td></tr></tbody>
        </table>
      </div>
    </template>
    <PayDialog v-if="payFor !== undefined" :bills="bills" :preselect="payFor ?? undefined" :mode="payMode" @close="payFor = undefined" @saved="reload" />
  </div>
</template>

<style scoped>
.kpi .lf{font-size:10.5px;color:#8a96ad;margin-top:4px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.kpi .lf.on{color:var(--brand-dk);font-weight:600}
.mut{color:#aab4c4}
.mx-wrap .tb{width:max-content;min-width:100%}
.mx-wrap .tb tfoot td{padding:9px 10px;border-top:1px solid var(--line);background:#f7f9fc;font-weight:700;color:#5b6673}
.mx-wrap .tb tfoot .num{color:var(--ink)}
</style>
