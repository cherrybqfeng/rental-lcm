<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '../api/client'
import { cloud, cloudSession } from '../cloud'
import PayDialog from '../components/PayDialog.vue'
import { run, usePage } from '../composables/usePage'
import { can } from '../stores/auth'
import { confirmBox, formAction, openForm, toast } from '../stores/dialog'
import { NEXT_LC, billStatus, dash, fmtArea, fmtMoney, fmtPct, lcLabel, REASON, todayLocal } from '../lib/format'
import type { PayBill } from '../lib/payments'
import { CHANGE_HELP, CHANGE_STATUS, CHANGE_TYPES, afterPayload, baLines, typeFields } from '../lib/changes'
import type { Any, Field } from '../lib/forms'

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
  // 待签约 → 已签约：非强校验，但提醒缺少签署版
  if (to === 'signed' && c.value?.lc === 'pending_sign' && !hasSignedDoc.value) {
    const ok = await confirmBox('尚未上传主合同签署版扫描件，是否继续确认签署？')
    if (!ok) return
  }
  if (await run(() => api(`/contracts/${enc}/transitions`, { method: 'POST', body: { to } }), `已${label}`)) await reload()
}
async function genPlan() {
  const redo = plan.value.items.length > 0
  const confirmMsg = redo ? '重新生成将作废现有（未核销的）收款计划并按合同条款重算，确认？' : '按合同条款生成收款计划？'
  const fields: Field[] = [
    { key: 'start_date', label: '起付日期', type: 'date', value: c.value?.rent_start ?? '' },
    { key: 'cycle_months', label: '付款频率', type: 'select', value: '3', options: [
      { value: '1', label: '月付' }, { value: '3', label: '季付' }, { value: '12', label: '年付' }
    ]},
  ]
  const v = await openForm({ title: '生成收款计划', sub: confirmMsg, submit: '生成', wide: true, fields })
  if (!v) return
  const body: Any = {}
  if (v.start_date) body.start_date = v.start_date
  if (v.cycle_months) body.cycle_months = Number(v.cycle_months)
  if (await run(() => api(`/contracts/${enc}/payment-plan`, { method: 'POST', body }), '收款计划已生成')) { tab.value = 'plan'; await reload() }
}
async function edit() {
  const ok = await formAction({ title: `编辑合同 ${props.no}`, sub: '仅草稿 / 待签约状态可直接编辑；其余须走变更单', wide: true, fields: [
    { key: 'tenant_id', label: '客户编号', value: c.value?.tenant_id ?? '', required: true },
    { key: 'area', label: '面积 ㎡', type: 'number', value: String(c.value?.area ?? ''), required: true },
    { key: 'rent_start', label: '起租日', type: 'date', value: c.value?.rent_start ?? '', required: true },
    { key: 'end_date', label: '到期日', type: 'date', value: c.value?.end_date ?? '', required: true },
    { key: 'monthly_rent', label: '月租金', type: 'number', value: String(c.value?.monthly_rent ?? ''), required: true },
    { key: 'price_day', label: '日单价 元/㎡/天', type: 'number', value: String(c.value?.price_day ?? '') },
    { key: 'escalation', label: '递增比例', type: 'number', value: String(c.value?.escalation ?? 0) },
    { key: 'pay_terms', label: '付款方式', value: c.value?.pay_terms ?? '', full: true },
    { key: 'remark', label: '备注', type: 'textarea', value: c.value?.remark ?? '', full: true, maxLength: 300 }] },
    (v) => api(`/contracts/${enc}`, { method: 'PATCH', body: {
      ...v,
      area: Number(v.area),
      monthly_rent: Number(v.monthly_rent),
      price_day: v.price_day ? Number(v.price_day) : null,
      escalation: v.escalation ? Number(v.escalation) : 0,
    } }), '已保存')
  if (ok) await reload()
}
async function deleteDraft() {
  if (!(await confirmBox(`确认删除草稿合同 ${props.no}？删除后临时编号将被回收，不可恢复。`))) return
  await run(() => api(`/contracts/${enc}`, { method: 'DELETE' }), `草稿 ${props.no} 已删除`)
  router.push({ name: 'contracts' })
}
async function startExit() {
  const r = await formAction({ title: `发起退租 ${props.no}`, submit: '发起退租', fields: [
    { key: 'reason', label: '退租类型', type: 'select', required: true, value: c.value?.lc === 'expired' ? 'expiry' : 'early', options: Object.entries(REASON).map(([value, label]) => ({ value, label })) },
    { key: 'planned_exit_date', label: '计划退租日', type: 'date', required: true, value: todayLocal() }] },
    (v) => api('/exits', { method: 'POST', body: { contract_id: props.no, ...v } }), '已发起退租')
  if (r) router.push({ name: 'exits' })
}
const canChange = computed(() => can('contract.create', 'full') && ['leasing', 'amended'].includes(c.value?.lc))
const canApprove = computed(() => can('approval.execute', 'full'))
const canEditPlan = computed(() => can('plan.edit_unreconciled', 'full') && ['leasing', 'amended', 'signed', 'expired'].includes(c.value?.lc))
const isTemp = computed(() => c.value?.contract_no?.endsWith('-temp'))
const canDeleteDraft = computed(() => can('contract.create', 'full') && c.value?.lc === 'draft')
const hasSignedDoc = computed(() => docs.value?.some((d: Any) => d.signed_flag === true))
const showUploadDoc = computed(() => c.value?.lc === 'pending_sign')

async function newChange() {
  const pick = await openForm({ title: '新建变更单', sub: '补充协议：先选类型', submit: '下一步', fields: [
    { key: 'type', label: '变更类型', type: 'select', required: true, value: '租金', options: CHANGE_TYPES.map((x) => ({ value: x, label: x })) }] })
  if (!pick) return
  const type = pick.type as string
  let tenants: { value: string; label: string }[] = []
  if (type === '主体') {
    const r = await run(() => api('/tenants?page_size=200'))
    if (!r || r === true) return
    tenants = r.items.filter((t: Any) => !t.blacklist_flag).map((t: Any) => ({ value: t.tenant_id, label: `${t.name}（${t.tenant_id}）` }))
  }
  const ok = await formAction({ title: `${type}变更`, sub: CHANGE_HELP[type], submit: '提交变更单', wide: true, fields: [
    ...typeFields(type, c.value ?? {}, tenants),
    { key: 'effective_at', label: type === '用途' || type === '主体' ? '生效日（可空）' : '生效日', type: 'date', required: type === '租金' || type === '付款' || type === '面积', placeholder: 'YYYY-MM-DD' },
    { key: 'doc_ref', label: '补充协议编号（批准前必填）', placeholder: '如 XY-2026-011' },
    { key: 'note', label: '变更说明', full: true, maxLength: 300 }] },
    (v) => api(`/contracts/${enc}/changes`, { method: 'POST', body: { type, after: afterPayload(type, v), effective_at: v.effective_at || undefined, doc_ref: v.doc_ref, note: v.note } }),
    '变更单已提交，待审批')
  if (ok) await loadTab()
}
async function editChange(x: Any) {
  const ok = await formAction({ title: `补充 ${x.no}`, sub: '仅草稿可改', submit: '保存', fields: [
    { key: 'doc_ref', label: '补充协议编号', value: x.doc_ref ?? '' },
    { key: 'effective_at', label: '生效日', type: 'date', value: x.effective_at ?? '' },
    { key: 'note', label: '变更说明', full: true, maxLength: 300, value: x.note ?? '' }] },
    (v) => api(`/changes/${encodeURIComponent(x.no)}`, { method: 'PATCH', body: Object.fromEntries(Object.entries(v).filter(([k, val]) => k !== 'effective_at' || val)) }), '已保存')
  if (ok) await loadTab()
}
async function decide(x: Any, action: 'approve' | 'reject') {
  const label = action === 'approve' ? '批准' : '驳回'
  if (!(await confirmBox(`确认${label}变更单 ${x.no}？${action === 'approve' ? '批准后若生效日已到将立即改写合同与未核销期次，不可撤销。' : ''}`, action === 'approve'))) return
  const r = await run(() => api('/approvals', { method: 'POST', body: { ref_type: 'change', ref_id: x.no, action } }))
  if (r && r !== true) {
    const s = r.summary
    toast(action === 'reject' ? '已驳回' : r.status === 'effective' ? `已生效：重算 ${s?.repriced ?? 0} 期、新增 ${s?.added ?? 0} 期、作废 ${s?.voided ?? 0} 期` : '已批准，待生效日到达后自动生效', 6000)
    await reload()
  }
}
async function applyDue() {
  const r = await run(() => api('/changes/apply-due', { method: 'POST' }))
  if (r && r !== true) { toast(r.applied.length ? `已生效：${r.applied.join('、')}` : '没有到期待生效的变更单'); await reload() }
}
async function reverseReceipt(r: Any) {
  const ok = await formAction({ title: `红冲收款 · ${r.bill_no}`, sub: `${r.paid_date} 收款 ${fmtMoney(r.amount)}：追加一条等额负数记录，原记录保留，该期次已收回退；一笔只能红冲一次`, submit: '确认红冲', fields: [
    { key: 'reason', label: '红冲原因', required: true, full: true, maxLength: 300, placeholder: '如：录错账单 / 重复登记' }] },
    (v) => api(`/receipts/${r.id}/reverse`, { method: 'POST', body: { reason: v.reason } }), '已红冲')
  if (ok) await loadTab()
}
async function editBill(b: Any) {
  const idx = plan.value.items.findIndex((x) => x.bill_no === b.bill_no) + 1
  const ok = await formAction({ title: `编辑收款计划 · 第 ${idx} 期`, sub: `${b.period_from} ~ ${b.period_to} · 仅未核销期次可改，前后值写入审计`, submit: '保存', fields: [
    { key: 'scope', label: '适用范围', type: 'select', required: true, value: 'this', options: [
      { value: 'this', label: '仅该帐期' },
      { value: 'subsequent', label: '该帐期及后续所有帐期（根据付款频率重算应付日）' }
    ]},
    { key: 'amount', label: '应收金额（元）', type: 'number', required: true, min: 0, value: String(b.amount) },
    { key: 'due_date', label: '应付日', type: 'date', required: true, value: b.due_date },
    { key: 'grace_days', label: '宽限天数', type: 'number', min: 0, value: String(b.grace_days ?? 0) },
    { key: 'reason', label: '修改原因', required: true, full: true, placeholder: '如：协商减免 / 开票调整' }] },
    (v) => api(`/receivables/${encodeURIComponent(b.bill_no)}/edit`, { method: 'PATCH', body: {
      amount: Number(v.amount),
      due_date: v.due_date,
      grace_days: Number(v.grace_days),
      scope: v.scope,
      reason: v.reason
    } }))
  if (ok && ok !== true) {
    let msg = '已保存'
    let hasCascadeErrors = false
    // Show plan total change if applicable
    if (ok.plan_total_before != null && ok.plan_total !== ok.plan_total_before) {
      msg += `；计划合计 ${fmtMoney(ok.plan_total_before)} → ${fmtMoney(ok.plan_total)}`
    }
    // Show cascade count if scope was 'subsequent'
    if (ok.scope === 'subsequent') {
      if (ok.cascade_count > 0) {
        msg += `；级联更新了 ${ok.cascade_count} 期`
      }
      // Show cascade errors and retry button if any
      if (ok.cascade_errors && ok.cascade_errors.length > 0) {
        hasCascadeErrors = true
        const count = ok.cascade_errors.length
        const first = ok.cascade_errors[0]
        msg += `；级联更新失败 ${count} 期（第 ${first.seq} 期：${first.error}）`
      }
    }
    toast(msg, 6000)

    // Show retry button for cascade errors
    if (hasCascadeErrors && ok.cascade_errors && ok.cascade_errors.length > 0) {
      if (await confirmBox(`级联更新失败 ${ok.cascade_errors.length} 期，是否重试失败的期次？`)) {
        const retryOk = await run(() => api(`/receivables/${encodeURIComponent(b.bill_no)}/edit/retry`, {
          method: 'POST',
          body: { failed_bills: ok.cascade_errors }
        }), '重试完成')
        if (retryOk && retryOk !== true) {
          let retryMsg = '重试完成'
          if (retryOk.plan_total_before != null && retryOk.plan_total !== retryOk.plan_total_before) {
            retryMsg += `；计划合计 ${fmtMoney(retryOk.plan_total_before)} → ${fmtMoney(retryOk.plan_total)}`
          }
          if (retryOk.cascade_count > 0) {
            retryMsg += `；本次级联更新 ${retryOk.cascade_count} 期`
          }
          if (retryOk.cascade_errors && retryOk.cascade_errors.length > 0) {
            retryMsg += `；仍有 ${retryOk.cascade_errors.length} 期失败，请检查数据后手动处理`
          }
          toast(retryMsg, 6000)
        }
      }
    }
    await reload()
  }
}

async function upload(e: Event) {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file) return
  const ok = await formAction({ title: `上传文档 · ${file.name}`, submit: '上传', fields: [
    { key: 'doc_type', label: '文档类型', type: 'select', value: '主合同', options: ['主合同', '补充协议', '交付验收单', '其他'].map((x) => ({ value: x, label: x })) },
    { key: 'signed', label: '是否签署版', type: 'select', value: 'false', options: [{ value: 'true', label: '是（签署版扫描件）' }, { value: 'false', label: '否' }] }] },
    async (m) => {
      const session = await cloudSession()
      if (!session) throw new Error('请先用 WorkBuddy 登录以启用云端附件存储')
      const sha = await sha256(file)
      const ext = (file.name.split('.').pop() || 'bin').toLowerCase().replace(/[^a-z0-9]/g, '') || 'bin'
      const path = cloud.storage.sharedPath(session.user.id, `contracts/${enc}/${Date.now()}-${sha.slice(0, 12)}.${ext}`)
      const up = await cloud.storage.upload(path, file, { contentType: file.type })
      if (up.error) throw new Error(up.error.message || '云端上传失败')
      return api(`/contracts/${enc}/documents`, { method: 'POST', body: {
        cloud_path: up.data.path, name: file.name, mime: file.type, size: file.size,
        sha256: sha, doc_type: m.doc_type, signed_flag: m.signed,
      } })
    },
    '文档已上传到云端（SHA-256 已记录）')
  if (ok) await loadTab()
}
async function uploadMainContract() {
  const input = document.createElement('input')
  input.type = 'file'
  input.accept = '.pdf,.png,.jpg,.jpeg'
  input.onchange = async (e: Event) => {
    const file = (e.target as HTMLInputElement).files?.[0]
    if (!file) return
    const session = await cloudSession()
    if (!session) { toast('请先用 WorkBuddy 登录以启用云端附件存储'); return }
    const sha = await sha256(file)
    const ext = (file.name.split('.').pop() || 'bin').toLowerCase().replace(/[^a-z0-9]/g, '') || 'bin'
    const path = cloud.storage.sharedPath(session.user.id, `contracts/${enc}/${Date.now()}-${sha.slice(0, 12)}.${ext}`)
    const up = await cloud.storage.upload(path, file, { contentType: file.type })
    if (up.error) { toast(up.error.message || '云端上传失败'); return }
    const res = await api(`/contracts/${enc}/documents`, { method: 'POST', body: {
      cloud_path: up.data.path, name: file.name, mime: file.type, size: file.size,
      sha256: sha, doc_type: '主合同', signed_flag: true,
    } })
    if (res) { toast('主合同签署版已上传'); await loadTab() }
  }
  input.click()
}

/** 计算文件 SHA-256（Web Crypto），与后端留证一致。 */
async function sha256(file: File): Promise<string> {
  const buf = await file.arrayBuffer()
  const digest = await crypto.subtle.digest('SHA-256', buf)
  return Array.from(new Uint8Array(digest)).map((b) => b.toString(16).padStart(2, '0')).join('')
}

/** 从云端下载附件：短时签名 URL，不落盘、不记录日志。 */
async function download(d: Any) {
  if (!d.cloud_path) { toast('该附件存放在本地文档库，云端不可下载'); return }
  const { data, error } = await cloud.storage.createSignedUrl(d.cloud_path, 600)
  if (error || !data?.signedUrl) { toast(error?.message || '生成下载链接失败'); return }
  const a = document.createElement('a')
  a.href = data.signedUrl
  a.download = d.name || 'download'
  a.target = '_blank'
  a.rel = 'noopener'
  a.click()
}
</script>

<template>
  <div class="main">
    <a class="back" @click="router.push({ name: 'contracts' })">← 返回合同目录</a>
    <div v-if="denied" class="denied">当前角色无权查看该合同。</div>
    <div v-else-if="!c" class="empty">{{ loading ? '载入中…' : '合同不存在' }}</div>
    <template v-else>
      <div class="pagehead">
        <div><h1>合同 {{ c.contract_no }} <span v-if="isTemp" class="badge b-warn">临时编号</span> · {{ c.tenant }}</h1>
          <div class="sub">{{ dash(c.unit_summary) }} · {{ fmtArea(c.area) }}㎡ · {{ dash(c.pay_terms) }}<span v-if="c.escalation"> · 第 2 年起递增 {{ +(c.escalation * 100).toFixed(2) }}%</span></div></div>
        <div class="acts">
          <span class="badge" :class="lc[1]" style="padding:5px 12px">{{ lc[0] }}</span>
          <button v-if="canEdit" class="btn btn-o" @click="edit">编辑</button>
          <button v-if="canDeleteDraft" class="btn btn-w" @click="deleteDraft">删除草稿</button>
          <button v-if="showUploadDoc" class="btn btn-o" @click="uploadMainContract">上传合同</button>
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
            <thead><tr><th>期数</th><th>科目</th><th>起止</th><th>应付日</th><th class="num">应收</th><th class="num">已收</th><th>税率</th><th>状态</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="(b, i) in plan.items" :key="b.bill_no">
                <td v-if="b.cat === '押金'" class="badge b-warn">押金</td>
                <td v-else>{{ i + 1 }}</td>
                <td v-if="b.cat !== '押金'" class="mono">{{ b.period_from }} ~ {{ b.period_to }}</td>
                <td v-else class="mono">—</td>
                <td class="mono">{{ b.due_date }}</td>
                <td class="num">{{ fmtMoney(b.amount) }}</td><td class="num">{{ fmtMoney(b.received) }}</td>
                <td class="mono">{{ b.tax_point != null ? `${+(b.tax_point * 100).toFixed(2)}%` : '—' }}</td>
                <td><span class="badge" :class="billStatus(b)[1]">{{ billStatus(b)[0] }}</span></td>
                <td class="op"><span v-if="b.outstanding > 0 && can('receivable.manage', 'full')" class="lnk" @click="payFor = b.bill_no">核销</span><span v-if="canEditPlan && !b.received && b.cat !== '押金'" class="lnk" style="margin-left:8px" @click="editBill(b)">编辑</span></td>
              </tr>
              <tr v-if="!plan.items.length"><td colspan="9" class="empty">尚未生成收款计划{{ canPlan ? '，可点右上角「生成收款计划」' : '' }}</td></tr>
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
            <thead><tr><th>收款日</th><th>账单 / 期间</th><th>科目</th><th class="num">金额</th><th>凭证号</th><th>经办</th><th>备注</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="(r, i) in receipts.items" :key="i" :style="r.is_reversal || r.reversed ? 'color:#8a96ad' : ''">
                <td class="mono">{{ r.paid_date }}</td><td class="mono">{{ r.bill_no }} · {{ r.period_from }}~{{ r.period_to }}</td><td>{{ r.cat }}</td>
                <td class="num">{{ fmtMoney(r.amount) }}</td><td class="mono">{{ dash(r.voucher_no) }}</td><td>{{ dash(r.operator) }}</td><td>{{ dash(r.is_reversal ? `${r.remark}：${r.reason}` : r.remark) }}</td>
                <td class="op"><span v-if="r.is_reversal" class="badge b-gray">红冲</span><span v-else-if="r.reversed" class="badge b-gray">已红冲</span><span v-else-if="can('receivable.manage', 'full')" class="lnk" @click="reverseReceipt(r)">红冲</span></td>
              </tr>
              <tr v-if="!receipts.items.length"><td colspan="8" class="empty">暂无收款记录</td></tr>
            </tbody>
          </table>
          <div v-if="receipts.items.length" style="display:flex;padding:9px 10px;border-top:1px solid var(--line);background:#f7f9fc;font-size:12px;font-weight:700"><span style="flex:1">已收合计</span><span class="mono">{{ fmtMoney(receipts.total) }}</span></div>
        </div>
      </div>

      <div v-show="tab === 'changes'" class="tabpane on">
        <div class="card t">
          <div v-if="canChange || canApprove" style="padding:10px 14px;border-bottom:1px solid var(--line);display:flex;gap:8px;align-items:center">
            <button v-if="canChange" class="btn btn-p btn-s" @click="newChange">＋ 新建变更单</button>
            <button v-if="canApprove" class="btn btn-o btn-s" @click="applyDue">应用到期变更</button>
            <span style="margin-left:auto;font-size:11.5px;color:#8a96ad">变更只新增、不覆盖历史；无补充协议编号不得批准；申请人不得审批自己的变更</span>
          </div>
          <table class="tb">
            <thead><tr><th>变更单</th><th>类型</th><th>前后对照</th><th>生效日</th><th>补充协议编号</th><th>状态</th><th>申请人 / 审批人</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="x in changes" :key="x.no">
                <td class="mono">{{ x.no }}</td><td>{{ x.type }}</td>
                <td><div v-for="l in baLines(x.before_after)" :key="l" style="font-size:12px">{{ l }}</div><div v-if="x.note" style="font-size:11px;color:#8a96ad">{{ x.note }}</div></td>
                <td class="mono">{{ dash(x.effective_at) }}</td><td class="mono">{{ dash(x.doc_ref) }}</td>
                <td><span class="badge" :class="CHANGE_STATUS[x.status]?.[1] ?? 'b-gray'">{{ CHANGE_STATUS[x.status]?.[0] ?? x.status }}</span></td>
                <td>{{ dash(x.created_by) }} / {{ dash(x.approved_by) }}</td>
                <td class="op">
                  <template v-if="x.status === 'draft'">
                    <span v-if="canChange" class="lnk" @click="editChange(x)">补充</span>
                    <span v-if="canApprove" class="lnk" style="margin-left:8px" @click="decide(x, 'approve')">批准</span>
                    <span v-if="canApprove" class="lnk" style="margin-left:8px" @click="decide(x, 'reject')">驳回</span>
                  </template>
                </td>
              </tr>
              <tr v-if="!changes.length"><td colspan="8" class="empty">暂无变更记录</td></tr>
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
          <div v-if="can('contract.create', 'full')" style="padding:10px 14px;border-bottom:1px solid var(--line);display:flex;gap:8px;align-items:center">
            <label class="btn btn-o btn-s" style="display:inline-block">＋ 上传文档（PDF / PNG / JPG，≤15MB）<input type="file" accept=".pdf,.png,.jpg,.jpeg" style="display:none" @change="upload" /></label>
            <span v-if="c.lc === 'pending_sign'" class="badge b-warn">待签约状态须上传主合同签署版</span>
            <span v-else-if="c.lc === 'signed' && !hasSignedDoc" class="badge b-warn">尚未上传签署版，无法起租生效</span>
          </div>
          <table class="tb">
            <thead><tr><th>文件</th><th>类型</th><th>版本</th><th>签署版</th><th class="num">大小</th><th>SHA-256</th><th>上传日</th><th>存储</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="d in docs" :key="d.doc_id"><td>{{ d.name }}</td><td>{{ d.doc_type }}</td><td>V{{ d.version }}</td><td><span v-if="d.signed_flag" class="badge b-ok">是</span><template v-else>—</template></td>
                <td class="num">{{ (d.size / 1024).toFixed(1) }} KB</td><td class="mono" :title="d.sha256">{{ String(d.sha256).slice(0, 16) }}…</td><td class="mono">{{ d.upload_at }}</td>
                <td><span class="badge" :class="d.cloud_path ? 'b-ok' : ''">{{ d.cloud_path ? '云端' : '本地' }}</span></td>
                <td>
                  <a v-if="d.cloud_path" class="btn btn-o btn-s" style="cursor:pointer" @click="download(d)">下载</a><template v-else>—</template>
                </td></tr>
              <tr v-if="!docs.length"><td colspan="9" class="empty">暂无文档{{ c.lc === 'pending_sign' ? '；确认签署前须上传签署版扫描件' : '' }}</td></tr>
            </tbody>
          </table>
        </div>
      </div>
    </template>
    <PayDialog v-if="payFor !== undefined" :bills="payBills" :preselect="payFor ?? undefined" @close="payFor = undefined" @saved="reload" />
  </div>
</template>
