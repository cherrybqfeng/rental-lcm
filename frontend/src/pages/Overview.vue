<script setup lang="ts">
import { computed, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { api } from '../api/client'
import { usePage } from '../composables/usePage'
import { auth, can } from '../stores/auth'
import { billStatus, fmtArea, fmtMoney, fmtYuan, todayLocal } from '../lib/format'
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
  if (can('unit.manage')) jobs.push(api('/units').then((r) => { units.value = r }))
  await Promise.all(jobs)
})

const active = computed(() => contracts.value.filter((c) => ['leasing', 'amended'].includes(c.lc)))
const area = computed(() => active.value.reduce((a, c) => a + c.area, 0))
const month = todayLocal().slice(0, 7)
const monthDue = computed(() => bills.value.filter((b) => b.due_date.startsWith(month)).reduce((a, b) => a + b.amount, 0))
const outstanding = computed(() => bills.value.reduce((a, b) => a + b.outstanding, 0))
const overdue = computed(() => bills.value.filter((b) => b.bill_status === 'overdue').sort((a, b) => b.overdue_days - a.overdue_days))
const expiring = computed(() => {
  const lim = new Date(Date.now() + 90 * 864e5).toISOString().slice(0, 10)
  return active.value.filter((c) => c.end_date <= lim).sort((a, b) => a.end_date.localeCompare(b.end_date))
})
const occupancy = computed(() => {
  const n = units.value.length
  const rented = units.value.filter((u) => ['在租', '退租中'].includes(u.unit_status)).length
  return n ? `${rented}/${n} 间 · 出租率 ${((rented / n) * 100).toFixed(1)}%` : ''
})
</script>

<template>
  <div class="main">
    <div class="pagehead">
      <div><h1>概览</h1><div class="sub">你好，{{ auth.user?.name }}<span v-if="occupancy"> ｜ 房源 {{ occupancy }}</span></div></div>
      <div class="acts">
        <button class="btn btn-o" :disabled="loading" @click="reload">刷新</button>
        <RouterLink v-if="can('contract.create', 'full')" class="btn btn-p" to="/contracts/new">＋ 新增合同</RouterLink>
      </div>
    </div>
    <div class="kpis">
      <div class="kpi"><div class="k">在租合同</div><div class="v">{{ active.length }}</div></div>
      <div class="kpi"><div class="k">在租面积</div><div class="v">{{ fmtArea(area) }} <span style="font-size:12px;color:#8a96ad">㎡</span></div></div>
      <div v-if="can('receivable.manage')" class="kpi"><div class="k">本月应收</div><div class="v" style="color:var(--brand-dk)">{{ fmtYuan(monthDue) }}</div></div>
      <div v-if="can('receivable.manage')" class="kpi"><div class="k">累计未收</div><div class="v" style="color:var(--bad)">{{ fmtYuan(outstanding) }}</div></div>
    </div>
    <div class="grid2">
      <div v-if="can('receivable.manage')" class="card t">
        <div style="padding:12px 16px;border-bottom:1px solid var(--line);font-size:13.5px;font-weight:700">逾期未收 <span class="badge b-bad">{{ overdue.length }}</span></div>
        <table class="tb">
          <thead><tr><th>承租人</th><th>应付日</th><th class="num">未收</th><th>状态</th></tr></thead>
          <tbody>
            <tr v-for="b in overdue.slice(0, 6)" :key="b.bill_no">
              <td>{{ b.tenant }}</td><td class="mono">{{ b.due_date }}</td><td class="num">{{ fmtMoney(b.outstanding) }}</td>
              <td><span class="badge b-bad">{{ billStatus(b)[0] }}</span></td>
            </tr>
            <tr v-if="!overdue.length"><td colspan="4" class="empty">没有逾期账单</td></tr>
          </tbody>
        </table>
        <div v-if="overdue.length > 6" class="pager"><RouterLink class="link" to="/ledger">查看全部 {{ overdue.length }} 条 →</RouterLink></div>
      </div>
      <div class="card t">
        <div style="padding:12px 16px;border-bottom:1px solid var(--line);font-size:13.5px;font-weight:700">90 天内到期合同 <span class="badge b-warn">{{ expiring.length }}</span></div>
        <table class="tb">
          <thead><tr><th>合同号</th><th>承租人</th><th>房号</th><th>到期日</th></tr></thead>
          <tbody>
            <tr v-for="c in expiring.slice(0, 6)" :key="c.contract_no" class="row-click" @click="$router.push({ name: 'contract-detail', params: { no: c.contract_no } })">
              <td class="mono">{{ c.contract_no }}</td><td>{{ c.tenant }}</td><td class="mono">{{ c.unit_summary }}</td><td class="mono">{{ c.end_date }}</td>
            </tr>
            <tr v-if="!expiring.length"><td colspan="4" class="empty">近 90 天没有到期合同</td></tr>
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
