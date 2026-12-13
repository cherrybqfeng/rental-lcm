<script setup lang="ts">
// 月度对账：上传源表（承租人 + 金额）→ 与系统口径逐分核对 → 差异逐项确认（须填原因）→ 签认
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '../api/client'
import { run, usePage } from '../composables/usePage'
import { can } from '../stores/auth'
import { confirmBox, formAction, toast } from '../stores/dialog'
import { downloadBlob, toCsv } from '../lib/csv'
import { fmtMoney, todayLocal } from '../lib/format'
import type { Any } from '../lib/forms'

const router = useRouter()
const month = ref(todayLocal().slice(0, 7))
const basis = ref('receivable')
const rec = ref<Any | null>(null)
const history = ref<Any[]>([])
const busy = ref(false)
const { loading, denied, reload } = usePage(async () => { history.value = (await api('/reconciliations')).items })
const canAct = computed(() => can('receivable.manage', 'full'))
const pending = computed(() => (rec.value?.items ?? []).filter((i: Any) => i.status !== '已确认').length)

async function runRecon(e: Event) {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file) return
  const fd = new FormData()
  fd.append('file', file); fd.append('month', month.value); fd.append('basis', basis.value)
  busy.value = true
  const r = await run(() => api('/reconciliations', { method: 'POST', body: fd }))
  busy.value = false
  if (r && r !== true) { rec.value = r; toast(r.items.length ? `发现 ${r.items.length} 项差异，请逐项确认后签认` : '✓ 逐分一致，已自动签认'); await reload() }
}
async function confirmItem(i: number) {
  const it = rec.value!.items[i]
  const r = await formAction({ title: `确认差异 · ${it.tenant}`, sub: `系统 ${fmtMoney(it.system)} / 源表 ${fmtMoney(it.source)} / 差异 ${fmtMoney(it.diff)}`, submit: '确认差异', fields: [
    { key: 'note', label: '原因 / 处理说明', required: true, full: true, type: 'textarea', maxLength: 200, placeholder: '如：源表漏计，已通知财务补录' }] },
    (v) => api(`/reconciliations/${rec.value!.id}/items/${i}/confirm`, { method: 'POST', body: { note: v.note } }))
  if (r && r !== true) rec.value = r
}
async function sign() {
  if (!(await confirmBox(`确认签认 ${rec.value!.month} 对账？签认后不可再改。`))) return
  const r = await run(() => api(`/reconciliations/${rec.value!.id}/sign`, { method: 'POST' }), '已签认')
  if (r && r !== true) { rec.value = r; await reload() }
}
function exportCsv() {
  const r = rec.value!
  downloadBlob(`对账-${r.month}-${r.basis === 'receivable' ? '应收' : '已收'}-${todayLocal()}.csv`, toCsv(['承租人', '系统（不含税）', '源表（不含税）', '差异（不含税）', '状态', '说明'],
    r.items.map((i: Any) => [i.tenant, i.system, i.source, i.diff, i.status, i.note])))
}
async function open(id: number) { const h = history.value.find((x) => x.id === id); if (h) rec.value = h }
</script>

<template>
  <div class="main">
    <a class="back" @click="router.push({ name: 'ledger' })">← 返回应收台账</a>
    <div class="pagehead">
      <div><h1>月度对账</h1><div class="sub">系统口径与源表逐分核对；差异逐项确认后签认，目标连续两个月差异为 0</div></div>
    </div>
    <div v-if="denied" class="denied">当前角色无权查看对账。</div>
    <template v-else>
      <div v-if="canAct" class="card">
        <h3>发起对账</h3>
        <div class="f-grid" style="grid-template-columns:1fr 1fr 1.6fr">
          <div><label>对账月份</label><input v-model="month" placeholder="YYYY-MM" /></div>
          <div><label>口径</label><select v-model="basis"><option value="receivable">应收（不含税，按应付日所在月）</option><option value="received">已收（不含税，按核销日所在月）</option></select></div>
          <div><label>源表（.xlsx / .csv，含「承租人」与「金额（不含税）」两列）</label><input type="file" accept=".xlsx,.csv" :disabled="busy" @change="runRecon" /></div>
        </div>
      </div>

      <div v-if="rec" class="card" style="margin-top:14px">
        <h3>{{ rec.month }} · {{ rec.basis === 'receivable' ? '应收（不含税）' : '已收（不含税）' }} <span class="badge" :class="rec.status === '已签认' ? 'b-ok' : 'b-warn'">{{ rec.status }}</span></h3>
        <div class="kpis">
          <div class="kpi"><div class="k">系统合计（不含税）</div><div class="v">{{ fmtMoney(rec.system_total) }}</div></div>
          <div class="kpi"><div class="k">源表合计（不含税）</div><div class="v">{{ fmtMoney(rec.source_total) }}</div></div>
          <div class="kpi"><div class="k">差异（系统 − 源表）</div><div class="v" :style="rec.diff ? 'color:var(--bad)' : 'color:var(--ok)'">{{ fmtMoney(rec.diff) }}</div></div>
          <div class="kpi"><div class="k">差异项 / 待确认</div><div class="v">{{ rec.items.length }} / {{ pending }}</div></div>
        </div>
        <div v-if="!rec.items.length" class="okbar">✓ 逐分一致，无差异项。{{ rec.signed_by ? `已由 ${rec.signed_by} 于 ${rec.signed_at} 签认。` : '' }}</div>
        <table v-else class="tb">
          <thead><tr><th>承租人</th><th class="num">系统</th><th class="num">源表</th><th class="num">差异</th><th>说明</th><th>状态</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="(i, k) in rec.items" :key="k">
              <td>{{ i.tenant }}</td><td class="num">{{ fmtMoney(i.system) }}</td><td class="num">{{ fmtMoney(i.source) }}</td><td class="num" style="color:var(--bad);font-weight:700">{{ fmtMoney(i.diff) }}</td>
              <td>{{ i.note || '—' }}</td><td><span class="badge" :class="i.status === '已确认' ? 'b-ok' : 'b-warn'">{{ i.status }}</span></td>
              <td class="op"><span v-if="canAct && rec.status !== '已签认' && i.status !== '已确认'" class="lnk" @click="confirmItem(k)">确认</span></td>
            </tr>
          </tbody>
        </table>
        <div style="margin-top:12px;display:flex;gap:8px">
          <button v-if="rec.items.length" class="btn btn-o" @click="exportCsv">导出差异清单</button>
          <button v-if="canAct && rec.status !== '已签认'" class="btn btn-p" :disabled="!!pending" @click="sign">签认</button>
        </div>
      </div>

      <div class="card t" style="margin-top:14px">
        <div style="padding:12px 16px;border-bottom:1px solid var(--line);font-weight:700">对账记录</div>
        <table class="tb"><thead><tr><th>月份</th><th>口径</th><th class="num">系统</th><th class="num">源表</th><th class="num">差异</th><th>状态</th><th>发起人</th><th>时间</th></tr></thead>
          <tbody>
            <tr v-for="h in history" :key="h.id" class="row-click" @click="open(h.id)">
              <td class="mono">{{ h.month }}</td><td>{{ h.basis === 'receivable' ? '应收（不含税）' : '已收（不含税）' }}</td><td class="num">{{ fmtMoney(h.system_total) }}</td><td class="num">{{ fmtMoney(h.source_total) }}</td>
              <td class="num">{{ fmtMoney(h.diff) }}</td><td><span class="badge" :class="h.status === '已签认' ? 'b-ok' : 'b-warn'">{{ h.status }}</span></td><td>{{ h.created_by }}</td><td class="mono">{{ h.created_at }}</td>
            </tr>
            <tr v-if="!history.length"><td colspan="8" class="empty">{{ loading ? '载入中…' : '暂无对账记录' }}</td></tr>
          </tbody></table>
      </div>
    </template>
  </div>
</template>
