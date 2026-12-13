<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'
import { api } from '../api/client'
import { usePage } from '../composables/usePage'
import { auth, can } from '../stores/auth'
import { billStatus, fmtArea, fmtMoney, fmtPct, fmtYuan, todayLocal } from '../lib/format'
import { PRESETS, billColor, inRange, resolveRange, summarize, type DateRange, type RangePreset } from '../lib/overview'
import type { Any } from '../lib/forms'

const contracts = ref<Any[]>([])
const bills = ref<Any[]>([])
const reminders = ref<Any[]>([])
const unread = ref(0)
const units = ref<Any[]>([])
const pendingChanges = ref<Any[]>([])

const { loading, reload } = usePage(async () => {
  const jobs: Promise<void>[] = [
    api('/contracts?page_size=200').then((r) => { contracts.value = r.items }),
    api('/reminders?read=false&page_size=6').then((r) => { reminders.value = r.items; unread.value = r.unread }),
  ]
  if (can('receivable.manage')) jobs.push(api('/receivables?page_size=200').then((r) => { bills.value = r.items }))
  if (can('approval.execute')) jobs.push(api('/changes?status=draft&page_size=20').then((r) => { pendingChanges.value = r.items }))
  if (can('unit.view')) jobs.push(api('/units').then((r) => { units.value = r }))
  await Promise.all(jobs)
})

// ── 日期筛选：默认「今年」，KPI 与全部图表均按此区间联动 ──────────────
const preset = ref<RangePreset>('year')
const custom = ref<DateRange>({ from: todayLocal(), to: todayLocal() })
const range = computed<DateRange>(() => resolveRange(preset.value, todayLocal(), custom.value))
const rangeLabel = computed(() => `${range.value.from} ~ ${range.value.to}`)

function pickPreset(p: RangePreset) {
  preset.value = p
  if (p === 'custom' && !custom.value.from) custom.value = { from: todayLocal(), to: todayLocal() }
}
watch(() => [custom.value.from, custom.value.to], () => { preset.value = 'custom' })

const sum = computed(() => summarize(contracts.value, bills.value, range.value))

// ── 联动后的列表 ──────────────────────────────────────────────────────
const overdue = computed(() => bills.value
  .filter((b) => inRange(b.due_date, range.value) && b.bill_status === 'overdue')
  .sort((a, b) => b.overdue_days - a.overdue_days))
const expiring = computed(() => contracts.value
  .filter((c) => inRange(c.end_date, range.value))
  .sort((a, b) => a.end_date.localeCompare(b.end_date)))
const occupancy = computed(() => {
  const n = units.value.length
  const rented = units.value.filter((u) => ['在租', '退租中'].includes(u.unit_status)).length
  return n ? `${rented}/${n} 间 · 出租率 ${((rented / n) * 100).toFixed(1)}%` : ''
})

// ── 图表几何 ──────────────────────────────────────────────────────────
const barMax = computed(() => Math.max(1, ...sum.value.monthly.flatMap((m) => [m.due, m.received])))
const barH = (v: number) => `${Math.round((v / barMax.value) * 100)}%`
const lcMax = computed(() => Math.max(1, ...sum.value.byLc.map((s) => s.count)))
const donutSegs = computed(() => {
  const CIRC = 2 * Math.PI * 42
  let offset = 0
  return sum.value.billMix.map((s) => {
    const len = sum.value.inRangeBills ? (s.count / sum.value.inRangeBills) * CIRC : 0
    const seg = { ...s, len, offset: -offset, color: billColor(s.key) }
    offset += len
    return seg
  })
})
</script>

<template>
  <div class="main">
    <div class="pagehead">
      <div><h1>概览</h1><div class="sub">你好，{{ auth.user?.name }}<span v-if="occupancy"> ｜ 房源 {{ occupancy }}</span></div></div>
      <div class="acts">
        <button class="btn btn-o" :disabled="loading" @click="reload">刷新</button>
      </div>
    </div>

    <!-- 日期筛选 -->
    <div class="card ov-filter">
      <span class="ov-lab">统计区间</span>
      <button v-for="p in PRESETS" :key="p.key" class="sbtn" :class="{ on: preset === p.key }" @click="pickPreset(p.key)">{{ p.label }}</button>
      <template v-if="preset === 'custom'">
        <input v-model="custom.from" type="date" class="ov-date" aria-label="开始日期">
        <span class="ov-sep">至</span>
        <input v-model="custom.to" type="date" class="ov-date" aria-label="结束日期">
      </template>
      <span class="ov-range">{{ rangeLabel }}</span>
    </div>

    <!-- KPI 卡片（随区间联动） -->
    <div class="kpis">
      <div class="kpi"><div class="k">在租合同</div><div class="v">{{ sum.activeContracts }}</div><div class="s">履约期与区间相交 · 在租状态</div></div>
      <div class="kpi"><div class="k">在租面积</div><div class="v">{{ fmtArea(sum.activeArea) }} <span style="font-size:12px;color:#8a96ad">㎡</span></div><div class="s">同期在租合同面积合计</div></div>
      <div v-if="can('receivable.manage')" class="kpi"><div class="k">区间应收（不含税）</div><div class="v" style="color:var(--brand-dk)">{{ fmtYuan(sum.due) }}</div><div class="s">应付日落在区间内 · {{ sum.inRangeBills }} 笔</div></div>
      <div v-if="can('receivable.manage')" class="kpi"><div class="k">区间未收（不含税）</div><div class="v" style="color:var(--bad)">{{ fmtYuan(sum.outstanding) }}</div><div class="s">逾期 {{ sum.overdueCount }} 笔 · 回收率 {{ fmtPct(sum.recoverRate, 0) }}</div></div>
    </div>

    <!-- 数据可视化 -->
    <div class="ov-viz">
      <div v-if="can('receivable.manage')" class="card ov-chart">
        <h3>应收 / 实收月度趋势（不含税） <span class="ov-hint">按应付日归集</span></h3>
        <div class="ov-legend"><i class="ov-dot" style="background:var(--brand)"></i>应收（不含税）<i class="ov-dot" style="background:var(--ok)"></i>实收（不含税）</div>
        <div class="ov-bars">
          <div v-for="m in sum.monthly" :key="m.month" class="ov-col" :title="`${m.month}｜应收 ${fmtYuan(m.due)}｜实收 ${fmtYuan(m.received)}`">
            <div class="ov-pair"><div class="ov-bar a" :style="{ height: barH(m.due) }"></div><div class="ov-bar b" :style="{ height: barH(m.received) }"></div></div>
            <div class="ov-lb">{{ m.month.slice(2) }}</div>
          </div>
          <div v-if="!sum.monthly.length" class="empty">当前区间没有账单</div>
        </div>
      </div>
      <div class="card ov-chart">
        <h3>合同状态分布 <span class="ov-hint">履约期相交</span></h3>
        <div class="ov-lcs">
          <div v-for="s in sum.byLc" :key="s.lc" class="ov-lc">
            <span class="ov-lc-n">{{ s.label }}</span>
            <div class="ov-track"><div class="ov-fill" :class="s.cls" :style="{ width: `${(s.count / lcMax) * 100}%` }"></div></div>
            <b>{{ s.count }}</b>
          </div>
          <div v-if="!sum.byLc.length" class="empty">当前区间没有合同</div>
        </div>
      </div>
      <div v-if="can('receivable.manage')" class="card ov-chart">
        <h3>账单回收结构 <span class="ov-hint">{{ sum.inRangeBills }} 笔</span></h3>
        <div class="ov-donut-wrap">
          <svg class="ov-donut" viewBox="0 0 100 100" role="img" aria-label="账单状态分布">
            <circle cx="50" cy="50" r="42" fill="none" stroke="var(--line)" stroke-width="12"></circle>
            <circle v-for="s in donutSegs" :key="s.key" cx="50" cy="50" r="42" fill="none" :stroke="s.color"
              stroke-width="12" :stroke-dasharray="`${s.len} ${2 * Math.PI * 42}`" :stroke-dashoffset="s.offset"
              transform="rotate(-90 50 50)"></circle>
            <text x="50" y="48" text-anchor="middle" class="ov-donut-v">{{ fmtPct(sum.recoverRate, 0) }}</text>
            <text x="50" y="61" text-anchor="middle" class="ov-donut-l">回收率</text>
          </svg>
          <div class="ov-legend-v">
            <div v-for="s in sum.billMix" :key="s.key" class="ov-lg"><i class="ov-dot" :style="{ background: billColor(s.key) }"></i>{{ s.label }} <b>{{ s.count }}</b></div>
            <div v-if="!sum.billMix.length" class="empty">无账单</div>
          </div>
        </div>
      </div>
    </div>

    <div class="grid2">
      <div v-if="can('receivable.manage')" class="card t">
        <div style="padding:12px 16px;border-bottom:1px solid var(--line);font-size:13.5px;font-weight:700">区间内逾期未收（不含税） <span class="badge b-bad">{{ overdue.length }}</span></div>
        <table class="tb">
          <thead><tr><th>承租人</th><th>应付日</th><th class="num">未收（不含税）</th><th>状态</th></tr></thead>
          <tbody>
            <tr v-for="b in overdue.slice(0, 6)" :key="b.bill_no">
              <td>{{ b.tenant }}</td><td class="mono">{{ b.due_date }}</td><td class="num">{{ fmtMoney(b.outstanding) }}</td>
              <td><span class="badge b-bad">{{ billStatus(b)[0] }}</span></td>
            </tr>
            <tr v-if="!overdue.length"><td colspan="4" class="empty">该区间没有逾期账单</td></tr>
          </tbody>
        </table>
        <div v-if="overdue.length > 6" class="pager"><RouterLink class="link" to="/ledger">查看全部 {{ overdue.length }} 条 →</RouterLink></div>
      </div>
      <div class="card t">
        <div style="padding:12px 16px;border-bottom:1px solid var(--line);font-size:13.5px;font-weight:700">区间内到期合同 <span class="badge b-warn">{{ expiring.length }}</span></div>
        <table class="tb">
          <thead><tr><th>合同号</th><th>承租人</th><th>房号</th><th>到期日</th></tr></thead>
          <tbody>
            <tr v-for="c in expiring.slice(0, 6)" :key="c.contract_no" class="row-click" @click="$router.push({ name: 'contract-detail', params: { no: c.contract_no } })">
              <td class="mono">{{ c.contract_no }}</td><td>{{ c.tenant }}</td><td class="mono">{{ c.unit_summary }}</td><td class="mono">{{ c.end_date }}</td>
            </tr>
            <tr v-if="!expiring.length"><td colspan="4" class="empty">该区间没有到期合同</td></tr>
          </tbody>
        </table>
      </div>
    </div>
    <div v-if="can('approval.execute')" class="card t" style="margin-top:14px">
      <div style="padding:12px 16px;border-bottom:1px solid var(--line);font-size:13.5px;font-weight:700">待审批变更单 <span class="badge b-warn">{{ pendingChanges.length }}</span></div>
      <table class="tb">
        <thead><tr><th>变更单</th><th>合同</th><th>承租人</th><th>类型</th><th>生效日</th><th>补充协议</th><th>申请人</th></tr></thead>
        <tbody>
          <tr v-for="x in pendingChanges" :key="x.no" class="row-click" @click="$router.push({ name: 'contract-detail', params: { no: x.contract_no } })">
            <td class="mono">{{ x.no }}</td><td class="mono">{{ x.contract_no }}</td><td>{{ x.tenant }}</td><td>{{ x.type }}</td><td class="mono">{{ x.effective_at ?? '—' }}</td><td class="mono">{{ x.doc_ref || '缺' }}</td><td>{{ x.created_by }}</td>
          </tr>
          <tr v-if="!pendingChanges.length"><td colspan="7" class="empty">没有待审批的变更单</td></tr>
        </tbody>
      </table>
    </div>
    <div class="card t" style="margin-top:14px">
      <div style="padding:12px 16px;border-bottom:1px solid var(--line);font-size:13.5px;font-weight:700">未读提醒 <span class="badge b-bad">{{ unread }}</span></div>
      <div style="padding:12px 14px;display:flex;flex-direction:column;gap:10px">
        <div v-for="r in reminders" :key="r.id" class="mp-card">
          <div style="display:flex;gap:8px;align-items:center"><span class="badge b-info">{{ r.category }}</span><span style="margin-left:auto;font-size:11px;color:#8a96ad">{{ r.fire_date }}</span></div>
          <div style="font-size:12.5px;margin-top:6px">{{ r.title }}</div>
        </div>
        <div v-if="!reminders.length" class="empty">没有未读提醒</div>
        <RouterLink v-if="unread > reminders.length" class="link" to="/reminders" style="font-size:12px">查看全部 →</RouterLink>
      </div>
    </div>
  </div>
</template>

<style scoped>
.ov-filter{display:flex;align-items:center;gap:7px;flex-wrap:wrap;padding:10px 14px;margin-bottom:14px}
.ov-lab{font-size:12px;color:#5b6673;font-weight:700;margin-right:2px}
.ov-sep{font-size:11.5px;color:#8a96ad}
.ov-date{font:12px var(--mono);border:1px solid var(--line);border-radius:7px;padding:4px 8px;color:var(--ink);background:#fff}
.ov-range{margin-left:auto;font-size:11px;color:#8a96ad;font-variant-numeric:tabular-nums}
.kpi .s{font-size:10.5px;color:#8a96ad;margin-top:4px}
.ov-viz{display:grid;grid-template-columns:1.5fr 1fr 1fr;gap:14px;margin-bottom:14px}
.ov-chart{padding:14px 16px;min-height:220px}
.ov-hint{font-size:11px;color:#8a96ad;font-weight:400;margin-left:6px}
.ov-legend{display:flex;align-items:center;gap:5px;font-size:11px;color:#5b6673;margin:6px 0 2px}
.ov-dot{display:inline-block;width:9px;height:9px;border-radius:2px;margin-right:2px}
.ov-bars{display:flex;align-items:flex-end;gap:9px;height:150px;padding-top:6px;overflow-x:auto}
.ov-col{flex:1;min-width:34px;display:flex;flex-direction:column;align-items:center;justify-content:flex-end;height:100%}
.ov-pair{display:flex;align-items:flex-end;justify-content:center;gap:3px;height:120px;width:100%}
.ov-bar{width:15px;border-radius:3px 3px 0 0;min-height:2px}
.ov-bar.a{background:var(--brand)} .ov-bar.b{background:var(--ok)}
.ov-lb{font-size:10px;color:#8a96ad;margin-top:5px;white-space:nowrap}
.ov-lcs{display:flex;flex-direction:column;gap:10px;margin-top:16px}
.ov-lc{display:flex;align-items:center;gap:8px;font-size:11.5px}
.ov-lc-n{width:78px;color:#5b6673;white-space:nowrap}
.ov-track{flex:1;height:9px;background:#eef1f6;border-radius:6px;overflow:hidden}
.ov-fill{height:100%;border-radius:6px}
.ov-lc b{width:18px;text-align:right;font-variant-numeric:tabular-nums}
.ov-donut-wrap{display:flex;align-items:center;gap:8px;margin-top:4px}
.ov-donut{width:120px;height:120px;flex:none}
.ov-donut-v{font-size:15px;font-weight:700;fill:var(--ink)}
.ov-donut-l{font-size:8px;fill:#8a96ad}
.ov-legend-v{flex:1;display:flex;flex-direction:column;gap:7px;font-size:11.5px;color:#5b6673}
.ov-lg{display:flex;align-items:center;gap:5px}
.ov-lg b{margin-left:auto;font-variant-numeric:tabular-nums}
@media (max-width:1180px){.ov-viz{grid-template-columns:1fr}.ov-range{margin-left:0}}
</style>
