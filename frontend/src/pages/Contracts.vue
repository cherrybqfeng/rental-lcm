<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import { api } from '../api/client'
import Pager from '../components/Pager.vue'
import { usePage } from '../composables/usePage'
import { usePager } from '../composables/usePager'
import { can } from '../stores/auth'
import { toCsv, downloadBlob } from '../lib/csv'
import { fmtArea, lcLabel, todayLocal } from '../lib/format'
import type { Any } from '../lib/forms'

const router = useRouter()
const items = ref<Any[]>([])
const summary = ref<Any>({ area: 0, by_lc: {} })
const status = ref('')
const keyword = ref('')
const expire = ref('')

const { loading, denied, reload } = usePage(async () => {
  const q = new URLSearchParams({ page_size: '200' })
  if (status.value) q.set('status', status.value)
  if (keyword.value.trim()) q.set('keyword', keyword.value.trim())
  if (expire.value) q.set('expiring_within_days', expire.value)
  const r = await api(`/contracts?${q}`)
  items.value = r.items
  summary.value = r.summary
})

let t: ReturnType<typeof setTimeout> | undefined
watch([status, expire], reload)
watch(keyword, () => { clearTimeout(t); t = setTimeout(reload, 300) })

const pager = usePager(items, 15)
const by = (...k: string[]) => k.reduce((a, x) => a + (summary.value.by_lc?.[x] ?? 0), 0)
// 面积合计口径：计租面积（后端 summary.area = Σ contract.area，即房源拉入的 rent_area；非合同面积 contract_area）
const sub = computed(() => `在租 ${by('leasing', 'amended')} · 已到期 ${by('expired')} · 退租中 ${by('vacating')} · 已终止 ${by('terminated')} ｜ 面积合计 ${Math.round(summary.value.area ?? 0).toLocaleString('en-US')} ㎡`)

/** 四级单价展示：元/㎡·天，保留 4 位；空值显示 — */
const unitPrice = (v: number | null | undefined) => (v == null ? '—' : `¥${Number(v).toFixed(4)}`)

function exportCsv() {
  downloadBlob(`租赁合同目录-${todayLocal()}.csv`, toCsv(
    ['合同编号', '承租人', '房号', '面积㎡', '合同单价', '让利单价', '成本单价', '实际单价', '起租日', '到期日', '状态', '未收（不含税）'],
    items.value.map((c) => [c.contract_no, c.tenant, c.unit_summary, c.area, c.unit_price_contract, c.unit_price_concession, c.unit_price_cost, c.unit_price_actual, c.rent_start, c.end_date, lcLabel(c.lc)[0], c.outstanding])))
}
</script>

<template>
  <div class="main">
    <div class="pagehead">
      <div><h1>租赁合同目录</h1><div class="sub">{{ sub }}</div></div>
      <div class="acts">
        <button v-if="can('admin.manage', 'full')" class="btn btn-o" @click="router.push({ name: 'imports', query: { source: 'contract_catalog' } })">导入存量</button>
        <button class="btn btn-o" :disabled="!items.length" @click="exportCsv">导出 CSV</button>
        <RouterLink v-if="can('contract.create', 'full')" class="btn btn-p" to="/contracts/new">＋ 新增合同</RouterLink>
      </div>
    </div>
    <div v-if="denied" class="denied">当前角色无权查看合同。</div>
    <template v-else>
      <div class="filters">
        <select v-model="status" class="sel">
          <option value="">状态：全部</option><option value="draft">草稿</option><option value="pending_sign">待签约</option><option value="signed">已签约</option>
          <option value="leasing">在租</option><option value="expired">已到期</option><option value="vacating">退租中</option><option value="terminated">已终止</option>
        </select>
        <select v-model="expire" class="sel">
          <option value="">到期：不限</option><option value="30">30 天内到期</option><option value="90">90 天内到期</option><option value="180">180 天内到期</option>
        </select>
        <input v-model="keyword" class="inp" style="width:200px" placeholder="搜索合同编号 / 承租人…" />
        <span style="margin-left:auto;font-size:12px;color:#8a96ad">共 {{ pager.total.value }} 条</span>
      </div>
      <div class="card t">
        <div class="mx-wrap">
          <table class="tb">
            <thead><tr><th>合同编号</th><th>承租人</th><th>房号</th><th class="num">面积 ㎡</th><th class="num">合同单价</th><th class="num">让利单价</th><th class="num">成本单价</th><th class="num">实际单价</th><th>起租日</th><th>到期日</th><th>状态</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="c in pager.slice.value" :key="c.contract_no" class="row-click" @click="router.push({ name: 'contract-detail', params: { no: c.contract_no } })">
                <td class="mono">{{ c.contract_no }}<span v-if="c.contract_no?.endsWith('-temp')" class="badge b-warn" style="margin-left:6px">临时</span></td><td>{{ c.tenant }}</td><td class="mono">{{ c.unit_summary }}</td>
                <td class="num">{{ fmtArea(c.area) }}</td>
                <td class="num mono">{{ unitPrice(c.unit_price_contract) }}</td><td class="num mono">{{ unitPrice(c.unit_price_concession) }}</td>
                <td class="num mono">{{ unitPrice(c.unit_price_cost) }}</td><td class="num mono">{{ unitPrice(c.unit_price_actual) }}</td>
                <td class="mono">{{ c.rent_start }}</td><td class="mono">{{ c.end_date }}</td>
                <td><span class="badge" :class="lcLabel(c.lc)[1]">{{ lcLabel(c.lc)[0] }}</span></td>
                <td class="lnk">详情</td>
              </tr>
              <tr v-if="!pager.slice.value.length"><td colspan="12" class="empty">{{ loading ? '载入中…' : '没有符合条件的合同' }}</td></tr>
            </tbody>
          </table>
        </div>
        <Pager v-model:page="pager.page.value" :pages="pager.pages.value" :total="pager.total.value" />
      </div>
    </template>
  </div>
</template>
