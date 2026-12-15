<script setup lang="ts">
// 退租管理：退租单列表 + 选中单据的八步进度与办理动作（发起 / 费用测算 / 押金结算 / 完成当前步 / 完结 / 取消），闸门由服务端执行
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '../api/client'
import { run, usePage } from '../composables/usePage'
import { can } from '../stores/auth'
import { confirmBox, formAction, toast } from '../stores/dialog'
import { EXIT_STEPS, EXIT_STEP_HELP, REASON, settlementText, todayLocal } from '../lib/format'
import type { Any } from '../lib/forms'

const router = useRouter()
const items = ref<Any[]>([])
const contracts = ref<Any[]>([])
const filter = ref('')
const q = ref('')
const sel = ref<string | null>(null)
const viewStep = ref(1)
const { loading, denied, reload } = usePage(async () => {
  const [e, c] = await Promise.all([api('/exits?page_size=200'), api('/contracts?page_size=200').catch(() => ({ items: [] }))])
  items.value = e.items; contracts.value = c.items
  if (!sel.value || !items.value.some((x) => x.no === sel.value)) sel.value = items.value.find((x) => x.status === 'active')?.no ?? null
  if (current.value) viewStep.value = Math.min(current.value.step ?? 1, 8)
})

const ST: Record<string, [string, string]> = { active: ['进行中', 'b-warn'], done: ['已完结', 'b-ok'], cancel: ['已取消', 'b-gray'] }
const shown = computed(() => items.value.filter((e) => (!filter.value || e.status === filter.value) && (!q.value || `${e.no}${e.contract_id}`.includes(q.value))))
const current = computed(() => items.value.find((e) => e.no === sel.value) ?? null)
const active = computed(() => items.value.filter((e) => e.status === 'active'))
const cnt = (r: string) => active.value.filter((e) => e.reason === r).length
const canAct = computed(() => can('exit.manage', 'full'))
const stepNo = computed(() => Math.min(Math.max(current.value?.step ?? 1, 1), 8))
const allDone = computed(() => (current.value?.done ?? []).includes(8))
const enc = (no: string) => encodeURIComponent(no)

function select(e: Any) { sel.value = e.no; viewStep.value = Math.min(e.step ?? 1, 8) }

async function start(preset?: string) {
  const list = contracts.value.filter((c) => ['leasing', 'expired'].includes(c.lc))
  const first = preset ?? list[0]?.contract_no
  const r = await formAction({ title: '发起退租', sub: '系统校验合同状态与八步闸门', submit: '发起退租', fields: [
    list.length
      ? { key: 'contract_id', label: '合同', type: 'select', required: true, full: true, value: first, options: list.map((c) => ({ value: c.contract_no, label: `${c.contract_no} · ${c.tenant} · ${c.unit_summary}（${c.lc === 'expired' ? '已到期' : '在租'}）` })) }
      : { key: 'contract_id', label: '合同号', required: true, full: true, placeholder: '须为在租 / 已到期状态的合同' },
    { key: 'reason', label: '退租类型', type: 'select', required: true, value: list.find((c) => c.contract_no === first)?.lc === 'expired' ? 'expiry' : 'early',
      options: Object.entries(REASON).map(([value, label]) => ({ value, label })) },
    { key: 'planned_exit_date', label: '计划退租日', type: 'date', required: true, value: todayLocal() }] },
    (v) => api('/exits', { method: 'POST', body: v }), '已发起退租')
  await reload()
  if (r) sel.value = r.no
}
async function guarded(fn: () => Promise<unknown>, ok: string) {
  const r = await run(fn, ok)
  await reload() // 失败多因状态已变（如他人已完成该步）：刷新到最新
  return r
}
async function doStep() {
  const e = current.value; if (!e) return
  if (!(await confirmBox(`确认完成 ${e.no} 第 ${stepNo.value} 步「${EXIT_STEPS[stepNo.value - 1]}」？完成后不可回退。`))) return
  await guarded(() => api(`/exits/${enc(e.no)}/steps/${stepNo.value}/complete`, { method: 'POST', body: {} }), `第 ${stepNo.value} 步「${EXIT_STEPS[stepNo.value - 1]}」已完成`)
}
async function settle() {
  const e = current.value; if (!e) return
  const r = await formAction({ title: `费用测算 ${e.no}`, sub: '只测算不保存', submit: '测算', fields: [
    { key: 'acceptance_date', label: '验收完成日', type: 'date', required: true, value: todayLocal() },
    { key: 'utilities', label: '水电等待结算费用（元，不含税）', type: 'number', min: 0, value: '0' },
    { key: 'overdue_days', label: '逾期未交还天数', type: 'number', min: 0, value: '0' }] },
    (v) => api(`/exits/${enc(e.no)}/settlement`, { method: 'POST', body: { utilities: Number(v.utilities) || 0, overdue_days: Math.trunc(Number(v.overdue_days)) || 0, acceptance_date: v.acceptance_date } }))
  if (r) toast(settlementText(r) + (r.refund_due_date ? `；退还截止 ${r.refund_due_date}` : ''), 9000)
}
async function deposit() {
  const e = current.value; if (!e) return
  const ok = await formAction({ title: `押金结算 ${e.no}`, sub: '扣项须逐项有依据（账单号 / 照片编号）', submit: '确认结算', fields: [
    { key: 'acceptance_date', label: '验收完成日', type: 'date', required: true, value: todayLocal() }],
    rows: { key: 'deduct_items', title: '押金扣项（可不填）', requiredWhenUsed: ['item', 'amount', 'basis'], hint: '每一行的「项目、金额、依据」须填全；没有扣项则留空。', columns: [
      { key: 'item', label: '项目', placeholder: '如 清洁费' }, { key: 'amount', label: '金额（元，不含税）', type: 'number', min: 0 }, { key: 'basis', label: '依据', placeholder: '账单号 / 照片编号' }] } },
    (v) => api(`/exits/${enc(e.no)}/deposit-settlement`, { method: 'POST', body: { acceptance_date: v.acceptance_date, deduct_items: (v.deduct_items as Any[]).map((r) => ({ item: r.item, amount: Number(r.amount), basis: r.basis })) } }), '押金已结算')
  if (ok !== undefined) {
    const r = ok as Any
    await reload()
    if (r?.refund_no) toast(`已生成押金退款单 ${r.refund_no}，应退 ${r.final_settlement ? '¥' + Number(r.final_settlement.final_balance).toFixed(2) : ''}；可在【应付台账】登记退款`, 9000)
    else if (r?.supplement_bill_no) toast(`押金不足抵扣，已生成应收补缴账单 ${r.supplement_bill_no}；可在【应收台账】收款`, 9000)
  }
}
async function close() {
  const e = current.value; if (!e) return
  if (!(await confirmBox(`确认完结 ${e.no}？合同将置为已终止，房源释放为空置，不可撤销。`, true))) return
  await guarded(() => api(`/exits/${enc(e.no)}/close`, { method: 'POST', body: {} }), `${e.no} 已完结，房源已释放`)
}
async function cancel() {
  const e = current.value; if (!e) return
  const ok = await formAction({ title: `取消退租 ${e.no}`, sub: `合同将回到「${e.prev_lc ?? '原状态'}」，房源恢复在租`, submit: '确认取消退租', danger: true,
    fields: [{ key: 'reason', label: '取消原因', required: true, full: true, placeholder: '如：客户决定续租' }] },
    (v) => api(`/exits/${enc(e.no)}/cancel`, { method: 'POST', body: { reason: v.reason } }), `${e.no} 已取消`)
  if (ok !== undefined) await reload()
}
</script>

<template>
  <div class="main">
    <div class="pagehead">
      <div><h1>退租管理</h1><div class="sub">进行中 {{ active.length }} 张（提前退租 {{ cnt('early') }} · 到期退租 {{ cnt('expiry') }} · 违约清退 {{ cnt('breach') }}）｜ 累计退租单 {{ items.length }} 张</div></div>
      <div class="acts"><button v-if="canAct" class="btn btn-p" @click="start()">＋ 发起退租</button></div>
    </div>
    <div v-if="denied" class="denied">当前角色无权查看退租。</div>
    <template v-else>
      <div class="filters">
        <span v-for="[v, n] in [['', '全部'], ['active', '进行中'], ['done', '已完结'], ['cancel', '已取消']]" :key="v" class="chip" :class="{ on: filter === v }" style="cursor:pointer" @click="filter = v">{{ n }}</span>
        <input v-model="q" class="inp" style="width:200px;margin-left:8px" placeholder="搜索退租单 / 合同号…" />
      </div>
      <div class="card t">
        <table class="tb">
          <thead><tr><th>退租单</th><th>合同</th><th>类型</th><th>状态</th><th>进度</th><th>计划退租日</th><th>实际退租</th></tr></thead>
          <tbody>
            <tr v-for="e in shown" :key="e.no" class="row-click" :style="sel === e.no ? 'background:#eef4ff' : ''" @click="select(e)">
              <td class="mono">{{ e.no }}</td>
              <td class="mono"><a class="link" @click.stop="router.push({ name: 'contract-detail', params: { no: e.contract_id } })">{{ e.contract_id }}</a></td>
              <td>{{ REASON[e.reason] ?? e.reason }}</td>
              <td><span class="badge" :class="ST[e.status]?.[1]">{{ ST[e.status]?.[0] ?? e.status }}</span></td>
              <td>{{ e.status === 'active' ? `第 ${e.step} / 8 步「${EXIT_STEPS[Math.min(e.step, 8) - 1]}」` : e.status === 'done' ? '八步已完成' : '—' }}</td>
              <td class="mono">{{ e.planned_exit_date ?? '—' }}</td><td class="mono">{{ e.actual_exit_date ?? '—' }}</td>
            </tr>
            <tr v-if="!shown.length"><td colspan="7" class="empty">{{ loading ? '载入中…' : '没有退租单' }}</td></tr>
          </tbody>
        </table>
      </div>
      <div v-if="current" class="card" style="margin-top:14px">
        <h3>{{ current.no }} · {{ REASON[current.reason] }} <span class="badge" :class="ST[current.status]?.[1]">{{ ST[current.status]?.[0] }}</span></h3>
        <div class="steps">
          <div v-for="(n, i) in EXIT_STEPS" :key="n" class="st" :class="{ cur: viewStep === i + 1, done: (current.done ?? []).includes(i + 1) }" style="cursor:pointer" @click="viewStep = i + 1">
            <span class="c">{{ i + 1 }}</span><div>{{ n }}</div>
          </div>
        </div>
        <div v-for="n in EXIT_STEPS.length" :key="n" v-show="viewStep === n" class="card" style="background:#fff;border:1px solid var(--line);box-shadow:none;margin-bottom:10px">
          <h3>第 {{ n }} 步 · {{ EXIT_STEPS[n - 1] }} <span class="badge" :class="(current.done ?? []).includes(n) ? 'b-ok' : current.status === 'active' && stepNo === n ? 'b-warn' : 'b-gray'">{{ (current.done ?? []).includes(n) ? '已完成' : current.status === 'active' && stepNo === n ? '当前办理' : '待办理' }}</span></h3>
          <div style="font-size:12.5px;color:#5b6673;line-height:1.9">{{ EXIT_STEP_HELP[n - 1] }}</div>
        </div>
        <div style="border-top:1px dashed var(--line);margin:12px 0"></div>
        <div v-if="current.status === 'active' && canAct" style="display:flex;gap:8px;flex-wrap:wrap">
          <button class="btn btn-p btn-s" :disabled="allDone" @click="doStep">{{ allDone ? '八步已全部完成' : `完成第 ${stepNo} 步「${EXIT_STEPS[stepNo - 1]}」` }}</button>
          <button class="btn btn-o btn-s" @click="settle">费用测算</button>
          <button class="btn btn-o btn-s" @click="deposit">押金结算</button>
          <button class="btn btn-o btn-s" @click="close">完结退租</button>
          <button class="btn btn-o btn-s" @click="cancel">取消退租</button>
        </div>
        <div v-else style="font-size:12px;color:#8a96ad">{{ current.status === 'active' ? '当前角色只读，无办理权限。' : '该退租单已结束，只读。' }}</div>
        <div v-if="current.refund_no || current.supplement_bill_no" class="card" style="margin-top:12px;background:#f7f9fc;border:1px solid var(--line);box-shadow:none">
          <h3>押金结算 · 资金单据</h3>
          <div v-if="current.refund_no" style="font-size:12.5px;color:#5b6673;line-height:1.9">
            应退 <b style="color:var(--brand-dk)">¥{{ Number(current.refund_amount ?? 0).toFixed(2) }}</b> ·
            退款单 <span class="mono">{{ current.refund_no }}</span> ·
            状态 {{ current.refund_status }} ·
            <a class="link" @click="router.push({ name: 'payables', query: { q: current.refund_no } })">到【应付台账】登记退款 →</a>
          </div>
          <div v-if="current.supplement_bill_no" style="font-size:12.5px;color:#5b6673;line-height:1.9">
            押金不足抵扣，已生成应收补缴账单 <span class="mono">{{ current.supplement_bill_no }}</span> ·
            <a class="link" @click="router.push({ name: 'ledger', query: { q: current.supplement_bill_no } })">到【应收台账】收款 →</a>
          </div>
        </div>
        <div class="wiz-foot" style="display:flex;align-items:center;margin-top:14px">
          <button class="btn btn-o" :disabled="viewStep === 1" @click="viewStep--">← 上一步</button>
          <div style="margin:0 auto;font-size:11.5px;color:#8a96ad">当前第 {{ viewStep }} 步 / 共 {{ EXIT_STEPS.length }} 步 · {{ EXIT_STEPS[viewStep - 1] }}</div>
          <button v-if="viewStep < EXIT_STEPS.length" class="btn btn-p" @click="viewStep++">下一步：{{ EXIT_STEPS[viewStep] }} →</button>
          <button v-else class="btn btn-o" :disabled="viewStep === EXIT_STEPS.length" @click="viewStep = EXIT_STEPS.length">已到最后一步</button>
        </div>
      </div>
    </template>
  </div>
</template>
