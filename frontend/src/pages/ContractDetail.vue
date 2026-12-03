<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '../api/client'
import PayDialog from '../components/PayDialog.vue'
import { run, usePage } from '../composables/usePage'
import { can } from '../stores/auth'
import { confirmBox, formAction, toast } from '../stores/dialog'
import { NEXT_LC, billStatus, dash, fmtArea, fmtMoney, fmtPct, lcLabel, REASON, todayLocal } from '../lib/format'
import type { PayBill } from '../lib/payments'
import type { Any } from '../lib/forms'

const props = defineProps<{ no: string }>()
const router = useRouter()
const c = ref<Any | null>(null)
const units = ref<Any[]>([])
const plan = ref<{ items: Any[]; total: number }>({ items: [], total: 0 })
const receipts = ref<{ items: Any[]; total: number }>({ items: [], total: 0 })
const changes = ref<Any[]>([])
const approvals = ref<Any[]>([])
const docs = ref<Any[]>([])
const tab = ref('basic')
const payFor = ref<string | null | undefined>(undefined) // undefined=关闭；string=预选账单
const enc = encodeURIComponent(props.no)

const { loading, denied, reload } = usePage(async () => {
  const [d, u, p] = await Promise.all([api(`/contracts/${enc}`), api(`/contracts/${enc}/units`), api(`/contracts/${enc}/payment-plan`)])
  c.value = d; units.value = u.items; plan.value = p
  await loadTab()
})

async function loadTab() {
  if (!c.value) return
  if (tab.value === 'records') receipts.value = await api(`/contracts/${enc}/receipts`)
  if (tab.value === 'changes' || tab.value === 'approvals') changes.value = (await api(`/contracts/${enc}/changes`)).items
  if (tab.value === 'approvals') { const nos = new Set(changes.value.map((x) => x.no)); approvals.value = ((await api('/approvals?page_size=200').catch(() => ({ items: [] }))).items as Any[]).filter((a) => nos.has(a.ref_id)) }
  if (tab.value === 'docs') docs.value = (await api(`/contracts/${enc}/documents`)).items
}
watch(tab, () => void loadTab().catch((e) => toast(String(e.message ?? e))))

const lc = computed(() => lcLabel(c.value?.lc ?? ''))
const next = computed(() => (can('contract.create', 'full') ? NEXT_LC[c.value?.lc ?? ''] ?? [] : []))
const canExit = computed(() => can('exit.manage', 'full') && ['leasing', 'expired'].includes(c.value?.lc))
const canPlan = computed(() => can('plan.edit_unreconciled', 'full') && c.value && !['draft', 'pending_sign'].includes(c.value.lc) && !plan.value.items.some((b) => b.received > 0))
const canEdit = computed(() => can('contract.create', 'full') && ['draft', 'pending_sign'].includes(c.value?.lc))
const freeDays = computed(() => c.value?.free_start && c.value?.free_end ? Math.round((Date.parse(c.value.free_end) - Date.parse(c.value.free_start)) / 864e5) + 1 : 0)
const payBills = computed<PayBill[]>(() => plan.value.items.map((b) => ({ ...b, contract_id: c.value!.contract_no, tenant: c.value!.tenant, cat: b.cat ?? '房租' }) as PayBill))

async function transition(to: string, label: string) {
  if (!(await confirmBox(`确认「${label}」？`))) return
  if (await run(() => api(`/contracts/${enc}/transitions`, { method: 'POST', body: { to } }), `已${label}`)) await reload()
}
async function genPlan() {
  const redo = plan.value.items.length > 0
  if (!(await confirmBox(redo ? '重新生成将作废现有（未核销的）收款计划并按合同条款重算，确认？' : '按合同条款生成收款计划？', redo))) return
  if (await run(() => api(`/contracts/${enc}/payment-plan`, { method: 'POST' }), '收款计划已生成')) { tab.value = 'plan'; await reload() }
}
async function edit() {
  const ok = await formAction({ title: `编辑合同 ${props.no}`, sub: '仅草稿 / 待签约状态可直接编辑；其余须走变更单', fields: [
    { key: 'pay_terms', label: '付款方式', value: c.value?.pay_terms ?? '', full: true, placeholder: '如 押三付三' },
    { key: 'remark', label: '备注', type: 'textarea', value: c.value?.remark ?? '', full: true, maxLength: 300 }] },
    (v) => api(`/contracts/${enc}`, { method: 'PATCH', body: v }), '已保存')
  if (ok) await reload()
}
async function startExit() {
  const r = await formAction({ title: `发起退租 ${props.no}`, submit: '发起退租', fields: [
    { key: 'reason', label: '退租类型', type: 'select', required: true, value: c.value?.lc === 'expired' ? 'expiry' : 'early', options: Object.entries(REASON).map(([value, label]) => ({ value, label })) },
    { key: 'planned_exit_date', label: '计划退租日', type: 'date', required: true, value: todayLocal() }] },
    (v) => api('/exits', { method: 'POST', body: { contract_id: props.no, ...v } }), '已发起退租')
  if (r) router.push({ name: 'exits' })
}
async function upload(e: Event) {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file) return
  const ok = await formAction({ title: `上传文档 · ${file.name}`, submit: '上传', fields: [
    { key: 'doc_type', label: '文档类型', type: 'select', value: '主合同', options: ['主合同', '补充协议', '交付验收单', '其他'].map((x) => ({ value: x, label: x })) },
    { key: 'signed', label: '是否签署版', type: 'select', value: 'false', options: [{ value: 'true', label: '是（签署版扫描件）' }, { value: 'false', label: '否' }] }] },
    (m) => { const fd = new FormData(); fd.append('file', file); fd.append('doc_type', m.doc_type); fd.append('signed_flag', m.signed); return api(`/contracts/${enc}/documents`, { method: 'POST', body: fd }) },
    '文档已上传（SHA-256 已记录）')
  if (ok) await loadTab()
}
</script>

<template>
  <div class="main">
    <a class="back" @click="router.push({ name: 'contracts' })">← 返回合同目录</a>
    <div v-if="denied" class="denied">当前角色无权查看该合同。</div>
    <div v-else-if="!c" class="empty">{{ loading ? '载入中…' : '合同不存在' }}</div>
    <template v-else>
      <div class="pagehead">
        <div><h1>合同 {{ c.contract_no }} · {{ c.tenant }}</h1>
          <div class="sub">{{ dash(c.unit_summary) }} · {{ fmtArea(c.area) }}㎡ · {{ dash(c.pay_terms) }}<span v-if="c.escalation"> · 第 2 年起递增 {{ +(c.escalation * 100).toFixed(2) }}%</span></div></div>
        <div class="acts">
          <span class="badge" :class="lc[1]" style="padding:5px 12px">{{ lc[0] }}</span>
          <button v-if="canEdit" class="btn btn-o" @click="edit">编辑</button>
          <button v-if="canPlan" class="btn btn-o" @click="genPlan">{{ plan.items.length ? '重新生成收款计划' : '生成收款计划' }}</button>
          <button v-for="n in next" :key="n.to" class="btn btn-p" @click="transition(n.to, n.label)">{{ n.label }}</button>
          <button v-if="canExit" class="btn btn-w" @click="startExit">发起退租</button>
        </div>
      </div>
      <div class="tabs">
        <span v-for="[k, n] in [['basic', '基本信息'], ['units', '房号清单'], ['plan', '收款计划'], ['records', '收款记录'], ['changes', '变更记录'], ['approvals', '审批记录'], ['docs', '文档']]" :key="k" class="t" :class="{ on: tab === k }" @click="tab = k">{{ n }}</span>
      </div>

      <div v-show="tab === 'basic'" class="tabpane on">
        <div class="grid2">
          <div class="card">
            <h3>日期与租金</h3>
            <div class="dl">
              <span class="dt">签约日</span><span class="dv mono">{{ dash(c.sign_date) }}</span><span></span>
              <span class="dt">生效日</span><span class="dv mono">{{ dash(c.effective_date) }}</span><span></span>
              <span class="dt">交付日</span><span class="dv mono">{{ dash(c.delivery_date) }}</span><span></span>
              <span class="dt">装修期</span><span class="dv mono">{{ c.fit_out_from ? `${c.fit_out_from} ~ ${dash(c.fit_out_to)}` : '—' }}</span><span></span>
              <span class="dt">免租期</span><span class="dv mono">{{ c.free_start ? `${c.free_start} ~ ${dash(c.free_end)}（${freeDays} 天）` : '—' }}</span><span></span>
              <span class="dt">起租日</span><span class="dv mono">{{ dash(c.rent_start) }}</span><span></span>
              <span class="dt">到期日</span><span class="dv mono">{{ dash(c.end_date) }}</span><span></span>
              <span class="dt">退租交还日</span><span class="dv mono">{{ dash(c.vacate_date) }}</span><span></span>
            </div>
            <div style="border-top:1px dashed var(--line);margin:12px 0"></div>
            <div class="dl">
              <span class="dt">月租金</span><span class="dv mono">{{ fmtMoney(c.monthly_rent) }}</span><span></span>
              <span class="dt">日单价</span><span class="dv mono">{{ c.price_day != null ? `¥${Number(c.price_day).toFixed(2)} /㎡·天` : '—' }}</span><span></span>
              <span class="dt">押金</span><span class="dv mono">{{ dash(c.pay_terms) }} · {{ fmtMoney(c.deposit_amount) }}</span><span></span>
              <span class="dt">递增</span><span class="dv mono">{{ c.escalation ? `第 2 年起 ${+(c.escalation * 100).toFixed(2)}% · 基数=${dash(c.escalation_base)}` : '无' }}</span><span></span>
              <span class="dt">NER</span><span class="dv mono">{{ c.ner != null ? `¥${Number(c.ner).toFixed(2)} /㎡·天` : '—' }}</span>
              <span v-if="c.concession_rate != null" class="badge" :class="c.concession_rate > 0.08 ? 'b-warn' : 'b-ok'">让利 {{ fmtPct(c.concession_rate) }}</span><span v-else></span>
            </div>
          </div>
          <div class="card">
            <h3>关联与快照</h3>
            <div class="dl">
              <span class="dt">承租方</span><span class="dv">{{ c.tenant }} <span class="mono" style="color:#8a96ad">{{ c.tenant_id }}</span></span><span></span>
              <span class="dt">成交渠道</span><span class="dv">{{ dash(c.agent_id) }}</span><span></span>
              <span class="dt">是否开票</span><span class="dv">{{ c.tax_included ? '是' : '否' }}</span><span></span>
              <span class="dt">税率快照</span><span class="dv mono">{{ c.tax_point != null ? `${+(c.tax_point * 100).toFixed(2)}%` : '—' }}</span><span></span>
              <span class="dt">收款账号快照</span><span class="dv mono">{{ dash(c.account_no) }}</span><span></span>
              <span class="dt">签署方式 / 状态</span><span class="dv mono">{{ dash(c.sign_mode) }} / {{ dash(c.sign_status) }}</span><span></span>
              <span class="dt">法定送达地址</span><span class="dv">{{ dash(c.notice_address) }}</span><span></span>
              <span class="dt">续租通知</span><span class="dv">提前 {{ dash(c.renew_notice_days) }} 天</span><span></span>
              <span class="dt">风险等级</span><span class="dv">{{ dash(c.risk_level) }}</span><span></span>
              <span class="dt">备注</span><span class="dv">{{ dash(c.remark) }}</span><span></span>
            </div>
          </div>
        </div>
      </div>

      <div v-show="tab === 'units'" class="tabpane on">
        <div class="card t">
          <table class="tb">
            <thead><tr><th>房号</th><th class="num">计租面积</th><th>主房号</th><th>起租日</th><th>退租日</th><th>拆分自</th><th>状态</th></tr></thead>
            <tbody>
              <tr v-for="u in units" :key="u.unit_id" :style="u.end_date ? 'color:#8a96ad' : ''">
                <td class="mono">{{ u.unit_id }}</td><td class="num">{{ fmtArea(u.rent_area) }}</td>
                <td><span v-if="u.is_primary" class="badge b-ok">是</span><template v-else>—</template></td>
                <td class="mono">{{ dash(u.start_date) }}</td><td class="mono">{{ dash(u.end_date) }}</td><td class="mono">{{ dash(u.split_from) }}</td>
                <td><span class="badge" :class="u.unit_status === '在租' ? 'b-ok' : 'b-gray'">{{ u.unit_status }}</span></td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <div v-show="tab === 'plan'" class="tabpane on">
        <div class="card t">
          <table class="tb">
            <thead><tr><th>期数</th><th>起止</th><th>应付日</th><th class="num">应收</th><th class="num">已收</th><th>税率</th><th>状态</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="(b, i) in plan.items" :key="b.bill_no">
                <td>{{ i + 1 }}</td><td class="mono">{{ b.period_from }} ~ {{ b.period_to }}</td><td class="mono">{{ b.due_date }}</td>
                <td class="num">{{ fmtMoney(b.amount) }}</td><td class="num">{{ fmtMoney(b.received) }}</td>
                <td class="mono">{{ b.tax_point != null ? `${+(b.tax_point * 100).toFixed(2)}%` : '—' }}</td>
                <td><span class="badge" :class="billStatus(b)[1]">{{ billStatus(b)[0] }}</span></td>
                <td class="op"><span v-if="b.outstanding > 0 && can('receivable.manage', 'full')" class="lnk" @click="payFor = b.bill_no">核销</span></td>
              </tr>
              <tr v-if="!plan.items.length"><td colspan="8" class="empty">尚未生成收款计划{{ canPlan ? '，可点右上角「生成收款计划」' : '' }}</td></tr>
            </tbody>
          </table>
          <div v-if="plan.items.length" style="display:flex;padding:9px 10px;border-top:1px solid var(--line);background:#f7f9fc;font-size:12px;font-weight:700">
            <span style="flex:1">合计（{{ plan.items.length }} 期 · {{ dash(c.pay_terms) }}）</span><span class="mono">{{ fmtMoney(plan.total) }}</span>
          </div>
        </div>
      </div>

      <div v-show="tab === 'records'" class="tabpane on">
        <div class="card t">
          <table class="tb">
            <thead><tr><th>收款日</th><th>账单 / 期间</th><th>科目</th><th class="num">金额</th><th>凭证号</th><th>经办</th><th>备注</th></tr></thead>
            <tbody>
              <tr v-for="(r, i) in receipts.items" :key="i">
                <td class="mono">{{ r.paid_date }}</td><td class="mono">{{ r.bill_no }} · {{ r.period_from }}~{{ r.period_to }}</td><td>{{ r.cat }}</td>
                <td class="num">{{ fmtMoney(r.amount) }}</td><td class="mono">{{ dash(r.voucher_no) }}</td><td>{{ dash(r.operator) }}</td><td>{{ dash(r.remark) }}</td>
              </tr>
              <tr v-if="!receipts.items.length"><td colspan="7" class="empty">暂无收款记录</td></tr>
            </tbody>
          </table>
          <div v-if="receipts.items.length" style="display:flex;padding:9px 10px;border-top:1px solid var(--line);background:#f7f9fc;font-size:12px;font-weight:700"><span style="flex:1">已收合计</span><span class="mono">{{ fmtMoney(receipts.total) }}</span></div>
        </div>
      </div>

      <div v-show="tab === 'changes'" class="tabpane on">
        <div class="card t">
          <table class="tb">
            <thead><tr><th>变更单</th><th>类型</th><th>状态</th><th>补充协议编号</th><th>生效日</th><th>审批人</th></tr></thead>
            <tbody>
              <tr v-for="x in changes" :key="x.no"><td class="mono">{{ x.no }}</td><td>{{ x.type }}</td><td><span class="badge b-info">{{ x.status }}</span></td><td class="mono">{{ dash(x.doc_ref) }}</td><td class="mono">{{ dash(x.effective_at) }}</td><td>{{ dash(x.approved_by) }}</td></tr>
              <tr v-if="!changes.length"><td colspan="6" class="empty">暂无变更记录</td></tr>
            </tbody>
          </table>
        </div>
      </div>

      <div v-show="tab === 'approvals'" class="tabpane on">
        <div class="card t">
          <table class="tb">
            <thead><tr><th>时间</th><th>对象</th><th>动作</th><th>经办人</th></tr></thead>
            <tbody>
              <tr v-for="a in approvals" :key="a.log_id"><td class="mono">{{ a.acted_at }}</td><td class="mono">{{ a.ref_type }} {{ a.ref_id }}</td><td>{{ a.action }}</td><td>{{ a.actor }}</td></tr>
              <tr v-if="!approvals.length"><td colspan="4" class="empty">暂无审批记录</td></tr>
            </tbody>
          </table>
        </div>
      </div>

      <div v-show="tab === 'docs'" class="tabpane on">
        <div class="card t">
          <div v-if="can('contract.create', 'full')" style="padding:10px 14px;border-bottom:1px solid var(--line)">
            <label class="btn btn-o btn-s" style="display:inline-block">＋ 上传文档（PDF / PNG / JPG，≤15MB）<input type="file" accept=".pdf,.png,.jpg,.jpeg" style="display:none" @change="upload" /></label>
          </div>
          <table class="tb">
            <thead><tr><th>文件</th><th>类型</th><th>版本</th><th>签署版</th><th class="num">大小</th><th>SHA-256</th><th>上传日</th></tr></thead>
            <tbody>
              <tr v-for="d in docs" :key="d.doc_id"><td>{{ d.name }}</td><td>{{ d.doc_type }}</td><td>V{{ d.version }}</td><td><span v-if="d.signed_flag" class="badge b-ok">是</span><template v-else>—</template></td>
                <td class="num">{{ (d.size / 1024).toFixed(1) }} KB</td><td class="mono" :title="d.sha256">{{ String(d.sha256).slice(0, 16) }}…</td><td class="mono">{{ d.upload_at }}</td></tr>
              <tr v-if="!docs.length"><td colspan="7" class="empty">暂无文档{{ c.lc === 'pending_sign' ? '；确认签署前须上传签署版扫描件' : '' }}</td></tr>
            </tbody>
          </table>
        </div>
      </div>
    </template>
    <PayDialog v-if="payFor !== undefined" :bills="payBills" :preselect="payFor ?? undefined" @close="payFor = undefined" @saved="reload" />
  </div>
</template>
