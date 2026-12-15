<script setup lang="ts">
// 存量导入：① 上传文件 → ② 字段映射 → ③ 校验预览（错误阻断 / 警告可导入）→ ④ 执行与三总数核对
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from '../api/client'
import Pager from '../components/Pager.vue'
import { run, usePage } from '../composables/usePage'
import { usePager } from '../composables/usePager'
import { confirmBox, toast } from '../stores/dialog'
import { downloadBlob, toCsv } from '../lib/csv'
import { fmtMoney, todayLocal } from '../lib/format'
import type { Any } from '../lib/forms'

const route = useRoute()
const router = useRouter()
const SOURCES: Record<string, { name: string; hint: string; header: string[]; sample: string[] }> = {
  contract_catalog: { name: '租赁合同目录（存量合同）', hint: '每行一份合同；多个房号用「、」分隔，面积按房号平均分摊；房号格式 楼|幢|房号，如 3|A|1203。',
    header: ['合同号', '承租人', '房号', '面积', '月租金（不含税）', '起租日', '到期日', '状态', '签约日', '押金（不含税）', '备注'],
    sample: ['2024-001', '示例公司', '3|A|1203', '168', '12775', '2024-05-01', '2027-04-30', '在租', '2024-04-01', '38325', ''] },
  ledger: { name: '应收台账（存量账单与收款）', hint: '每行一笔应收账单；填「已收」会同时生成核销记录。须先导入租赁合同目录。',
    header: ['合同号', '应付日', '应收（不含税）', '已收（不含税）', '科目', '期间起', '期间止', '收款日', '凭证号'],
    sample: ['2024-001', '2024-05-05', '38640', '38640', '房租', '2024-05-01', '2024-07-31', '2024-05-06', 'TF-20240506'] },
}
const source = ref<string>(String(route.query.source ?? '') in SOURCES ? String(route.query.source) : 'contract_catalog')
const batch = ref<Any | null>(null)
const mapping = ref<Record<string, string>>({}) // 表头 → 目标字段（'' = 不导入）
const result = ref<Any | null>(null)
const history = ref<Any[]>([])
const busy = ref(false)
const step = computed(() => (!batch.value ? 1 : batch.value.status === 'executed' ? 4 : batch.value.status === 'validated' ? 3 : 2))

const { loading, denied, reload } = usePage(async () => { history.value = (await api('/imports?page_size=20')).items })

const errors = computed<Any[]>(() => batch.value?.report?.errors ?? [])
const warnings = computed<Any[]>(() => batch.value?.report?.warnings ?? [])
const ePager = usePager(errors, 10)
const wPager = usePager(warnings, 10)
const labelOf = (key: string) => batch.value?.targets.find((t: Any) => t.key === key)?.label ?? key
const miss = computed(() => (batch.value?.targets ?? []).filter((t: Any) => t.required && !Object.values(mapping.value).includes(t.key)).map((t: Any) => t.label))

function downloadTemplate() {
  const s = SOURCES[source.value]
  downloadBlob(`${source.value}-模板.csv`, toCsv(s.header, [s.sample]))
}

async function upload(e: Event) {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file) return
  const fd = new FormData()
  fd.append('file', file); fd.append('source', source.value)
  busy.value = true
  const r = await run(() => api('/imports', { method: 'POST', body: fd }))
  busy.value = false
  if (r && r !== true) { batch.value = r; mapping.value = { ...r.mapping }; result.value = null }
}

async function validate() {
  busy.value = true
  const r = await run(() => api(`/imports/${batch.value!.import_id}/mapping`, { method: 'PUT', body: { mapping: Object.fromEntries(Object.entries(mapping.value).filter(([, v]) => v)) } }))
  busy.value = false
  if (r && r !== true) batch.value = r
}

async function execute() {
  const b = batch.value!
  const n = b.report.total
  if (!(await confirmBox(`确认导入 ${n} 行？${warnings.value.length ? `其中 ${warnings.value.length} 条警告（如新建客户 / 房号）会按提示处理。` : ''}整批原子入库，不可撤销。`, true))) return
  busy.value = true
  const r = await run(() => api(`/imports/${b.import_id}/execute`, { method: 'POST' }), '导入完成')
  busy.value = false
  if (r && r !== true) { batch.value = r; result.value = r.result; await reload() }
  else await refreshBatch()
}
async function refreshBatch() { if (batch.value) { const r = await run(() => api(`/imports/${batch.value!.import_id}`)); if (r && r !== true) batch.value = r } }

function exportReport() {
  const b = batch.value!
  const rows = [...errors.value.map((x) => ['错误', x.row, labelOf(x.field), x.message]), ...warnings.value.map((x) => ['警告', x.row, labelOf(x.field), x.message])]
  downloadBlob(`${b.import_id}-校验报告-${todayLocal()}.csv`, toCsv(['级别', '文件行号', '字段', '说明'], rows))
}
function again() { batch.value = null; result.value = null; mapping.value = {} }
function totalsRows(t: Any): [string, string, string][] {
  const f = t.file, s = t.system
  return Object.keys(f).map((k) => [({ contracts: '合同份数', area: '面积合计 ㎡', monthly_rent: '月租金合计（不含税）', rows: '行数', amount: '应收合计（不含税）', received: '已收合计（不含税）', outstanding: '未收合计（不含税）' } as Any)[k] ?? k,
    String(['area', 'monthly_rent', 'amount', 'received', 'outstanding'].includes(k) ? fmtMoney(f[k]).replace('¥', '') : f[k]), String(['area', 'monthly_rent', 'amount', 'received', 'outstanding'].includes(k) ? fmtMoney(s[k]).replace('¥', '') : s[k])])
}
const ST: Record<string, [string, string]> = { uploaded: ['已上传', 'b-gray'], mapped: ['已映射', 'b-info'], validated: ['已校验', 'b-warn'], executed: ['已导入', 'b-ok'] }
</script>

<template>
  <div class="main">
    <a class="back" @click="router.back()">← 返回</a>
    <div class="pagehead">
      <div><h1>存量导入</h1><div class="sub">文件 → 字段映射 → 校验预览 → 导入；错误行阻断整批，警告行可导入；导入前后三总数核对</div></div>
      <div class="acts"><button class="btn btn-o" @click="downloadTemplate">下载模板 CSV</button></div>
    </div>
    <div v-if="denied" class="denied">仅系统管理员可导入存量数据。</div>
    <template v-else>
      <div class="steps">
        <div v-for="(n, i) in ['上传文件', '字段映射', '校验预览', '导入结果']" :key="n" class="st" :class="{ cur: step === i + 1, done: step > i + 1 }"><span class="c">{{ i + 1 }}</span><div>{{ n }}</div></div>
      </div>

      <div v-if="step === 1" class="card">
        <h3>① 选择导入类型并上传文件</h3>
        <div class="f-grid" style="grid-template-columns:1fr 1fr">
          <div>
            <label>导入类型</label>
            <select v-model="source"><option v-for="(s, k) in SOURCES" :key="k" :value="k">{{ s.name }}</option></select>
          </div>
          <div>
            <label>文件（.xlsx / .csv，≤10MB、≤5000 行）</label>
            <input type="file" accept=".xlsx,.csv" :disabled="busy" @change="upload" />
          </div>
        </div>
        <div style="font-size:12px;color:#5b6673;margin-top:12px;line-height:1.8">{{ SOURCES[source].hint }}<br />必填列：{{ source === 'contract_catalog' ? '合同号、承租人、房号、面积、月租金（不含税）、起租日、到期日' : '合同号、应付日、应收（不含税）' }}。表头名可不同，下一步手动映射。</div>
      </div>

      <div v-if="step === 2" class="card">
        <h3>② 字段映射 <span class="badge b-gray">{{ batch!.filename }} · {{ batch!.total }} 行</span></h3>
        <table class="tb">
          <thead><tr><th>文件表头</th><th>示例（首行）</th><th>导入到</th></tr></thead>
          <tbody>
            <tr v-for="(h, i) in batch!.headers" :key="h">
              <td><b>{{ h }}</b></td><td class="mono">{{ batch!.sample[0]?.[i] || '—' }}</td>
              <td><select v-model="mapping[h]" class="sel"><option value="">（不导入）</option><option v-for="t in batch!.targets" :key="t.key" :value="t.key">{{ t.label }}{{ t.required ? ' *' : '' }}</option></select></td>
            </tr>
          </tbody>
        </table>
        <div v-if="miss.length" class="warnbar" style="margin-top:10px">必填字段未映射：{{ miss.join('、') }}</div>
        <div style="margin-top:12px;display:flex;gap:8px"><button class="btn btn-o" @click="again">重新选择文件</button><button class="btn btn-p" :disabled="busy || !!miss.length" @click="validate">校验</button></div>
      </div>

      <template v-if="step === 3">
        <div class="kpis">
          <div class="kpi"><div class="k">总行数</div><div class="v">{{ batch!.report.total }}</div></div>
          <div class="kpi"><div class="k">可导入</div><div class="v" style="color:var(--ok)">{{ batch!.report.valid }}</div></div>
          <div class="kpi"><div class="k">错误行</div><div class="v" style="color:var(--bad)">{{ batch!.report.error_rows }}</div></div>
          <div class="kpi"><div class="k">警告</div><div class="v" style="color:var(--warn)">{{ warnings.length }}</div></div>
        </div>
        <div v-if="errors.length" class="card t"><div style="padding:12px 16px;border-bottom:1px solid var(--line);font-weight:700;color:var(--bad)">错误（须修正文件后重新上传，整批不会导入）</div>
          <table class="tb"><thead><tr><th style="width:80px">文件行</th><th style="width:110px">字段</th><th>说明</th></tr></thead>
            <tbody><tr v-for="(x, i) in ePager.slice.value" :key="i"><td class="mono">{{ x.row }}</td><td>{{ labelOf(x.field) }}</td><td>{{ x.message }}</td></tr></tbody></table>
          <Pager v-model:page="ePager.page.value" :pages="ePager.pages.value" :total="ePager.total.value" />
        </div>
        <div v-else class="okbar" style="margin-bottom:12px">✓ 没有错误行，可以导入。</div>
        <div v-if="warnings.length" class="card t" style="margin-top:12px"><div style="padding:12px 16px;border-bottom:1px solid var(--line);font-weight:700;color:var(--warn)">警告（可导入，请知悉）</div>
          <table class="tb"><thead><tr><th style="width:80px">文件行</th><th style="width:110px">字段</th><th>说明</th></tr></thead>
            <tbody><tr v-for="(x, i) in wPager.slice.value" :key="i"><td class="mono">{{ x.row }}</td><td>{{ labelOf(x.field) }}</td><td>{{ x.message }}</td></tr></tbody></table>
          <Pager v-model:page="wPager.page.value" :pages="wPager.pages.value" :total="wPager.total.value" />
        </div>
        <div style="margin-top:14px;display:flex;gap:8px">
          <button class="btn btn-o" @click="batch!.status = 'mapped'">← 调整映射</button>
          <button class="btn btn-o" :disabled="!errors.length && !warnings.length" @click="exportReport">导出校验报告</button>
          <button class="btn btn-p" :disabled="busy || !!errors.length" @click="execute">导入 {{ batch!.report.valid }} 行</button>
          <button class="btn btn-o" @click="again">放弃</button>
        </div>
      </template>

      <div v-if="step === 4" class="card">
        <h3>④ 导入完成 <span class="badge b-ok">{{ batch!.import_id }}</span></h3>
        <div class="dl">
          <template v-if="batch!.source === 'contract_catalog'">
            <span class="dt">新增合同</span><span class="dv mono">{{ batch!.result.inserted_contracts }}</span><span></span>
            <span class="dt">新建客户</span><span class="dv mono">{{ batch!.result.inserted_tenants }}</span><span></span>
            <span class="dt">新建房号</span><span class="dv mono">{{ batch!.result.inserted_units }}</span><span></span>
          </template>
          <template v-else><span class="dt">新增账单</span><span class="dv mono">{{ batch!.result.inserted_ledgers }}</span><span></span></template>
        </div>
        <h4 style="margin:14px 0 6px">三总数核对（文件 vs 入库）<span class="badge" :class="batch!.result.match ? 'b-ok' : 'b-bad'" style="margin-left:8px">{{ batch!.result.match ? '一致' : '不一致，请核查' }}</span></h4>
        <table class="tb"><thead><tr><th>项目</th><th class="num">文件</th><th class="num">系统</th></tr></thead>
          <tbody><tr v-for="r in totalsRows(batch!.result.totals)" :key="r[0]"><td>{{ r[0] }}</td><td class="num mono">{{ r[1] }}</td><td class="num mono">{{ r[2] }}</td></tr></tbody></table>
        <div style="margin-top:14px;display:flex;gap:8px"><button class="btn btn-o" @click="again">再导入一个文件</button>
          <button class="btn btn-p" @click="router.push({ name: batch!.source === 'ledger' ? 'ledger' : 'contracts' })">查看{{ batch!.source === 'ledger' ? '应收台账' : '租赁合同目录' }}</button></div>
      </div>

      <div class="card t" style="margin-top:14px">
        <div style="padding:12px 16px;border-bottom:1px solid var(--line);font-weight:700">导入历史</div>
        <table class="tb"><thead><tr><th>批次</th><th>类型</th><th>文件</th><th class="num">行数</th><th>状态</th><th>操作人</th><th>时间</th></tr></thead>
          <tbody>
            <tr v-for="h in history" :key="h.import_id"><td class="mono">{{ h.import_id }}</td><td>{{ SOURCES[h.source]?.name ?? h.source }}</td><td>{{ h.filename }}</td><td class="num">{{ h.total }}</td>
              <td><span class="badge" :class="ST[h.status]?.[1]">{{ ST[h.status]?.[0] ?? h.status }}</span></td><td>{{ h.created_by }}</td><td class="mono">{{ h.created_at }}</td></tr>
            <tr v-if="!history.length"><td colspan="7" class="empty">{{ loading ? '载入中…' : '暂无导入记录' }}</td></tr>
          </tbody></table>
      </div>
    </template>
  </div>
</template>
