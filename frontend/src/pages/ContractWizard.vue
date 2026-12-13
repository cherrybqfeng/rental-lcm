<script setup lang="ts">
// 新建合同向导：合作主体 → 客户 → 房源 → 租期（含物业期间）→ 租金与优惠（实时测算）→ 确认提交并送审
import { computed, nextTick, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '../api/client'
import { run, usePage } from '../composables/usePage'
import { confirmBox, formAction, toast } from '../stores/dialog'
import { fmtArea, fmtMoney, todayLocal } from '../lib/format'
import { ALL_DATE_FIELDS, CONCESSION_OPTIONS, buildPayload, draftHasContent, freeSpanLabel, listPrice, nextDay, propFreeDays, propertyArea, propertyMonthly, rentFreeDays, totalArea, validateForQuote, validateWizard, type WizardDraft, type WizardState } from '../lib/wizard'
import { isDate, type Any } from '../lib/forms'

const router = useRouter()
const STEPS = ['合作主体', '客户', '房源', '日期', '租金与优惠', '确认']
// 第 4 步三段日期：均按 3 列布局，三段列宽对齐；其余日期仍在数据模型 / 提交载荷 / 合同详情中保留
const TERM_DATES = [
  { key: 'sign_date', label: '签约日', required: true },
  { key: 'effective_date', label: '生效日', required: true },
  { key: 'end_date', label: '到期日', required: true },
]
const LEASE_DATES = [
  { key: 'free_start', label: '免租日起', required: false },
  { key: 'free_end', label: '免租日止', required: false },
  { key: 'rent_start', label: '起租日（默认=免租日+1）', required: true },
]
const PROP_TERM_DATES = [
  { key: 'prop_start_date', label: '起算日（默认=生效日）', required: true },
]
const step = ref(1)
const tenants = ref<Any[]>([])
const units = ref<Any[]>([])
const payTermsList = ref<Any[]>([])
const entities = ref<Any[]>([])
const accounts = ref<Any[]>([])
const taxRates = ref<Any[]>([])
const agents = ref<Any[]>([])
const freeModes = ref<Any[]>([])
const tq = ref('')
const tLevel = ref('')
const s = reactive<WizardState>({
  billing: { entityId: null, accountId: null, taxRateId: null, needInvoice: true },
  tenant: null, units: [], dates: { sign_date: todayLocal() }, quarterly: 0, contractArea: null, escalationPct: 0,
  escalationBase: '上一年度租金', propertyUnitPrice: 8, propertyArea: null,
  chips: [], freeMode: '', propFreeMode: '', payTerms: '押三付三', depositMonths: 3,
})
const quarterlyText = ref('')
const propertyAreaText = ref('')  // 默认随合同面积预填，可手改
const contractAreaText = ref('')  // 合同面积：手动录入（仅数字）
const quote = ref<Any | null>(null)
const submitting = ref(false)
let idem = ''
let propStartAuto = ''
let propAreaManual = false   // 用户手改过计算面积后不再自动跟随合同面积
let syncingPropArea = false

// ── 未保存填写的本地暂存（sessionStorage + watch 防抖）──────────────────
// 关标签页即失效、刷新可恢复；每敲一下不清空计时器，停手 300ms 才写入一次。
const DRAFT_KEY = 'rental-lcm:contract-wizard-draft'
const restorable = ref<WizardDraft | null>(null)  // 检测到的可恢复暂存（未确认前展示提示条）
let hydrated = false  // 恢复回填期间暂停写入，避免覆盖暂存
let hydrateTimer: ReturnType<typeof setTimeout> | undefined

function readDraft(): WizardDraft | null {
  try {
    const raw = sessionStorage.getItem(DRAFT_KEY)
    if (!raw) return null
    const d = JSON.parse(raw) as WizardDraft
    return draftHasContent(d) ? d : null
  } catch { return null }
}
function writeDraft() {
  if (!hydrated || !draftHasContent({ state: s, step: step.value } as WizardDraft)) return
  try {
    const d: WizardDraft = {
      step: step.value,
      state: JSON.parse(JSON.stringify(s)),
      texts: { quarterly: quarterlyText.value, propertyArea: propertyAreaText.value, contractArea: contractAreaText.value },
      savedAt: Date.now(),
    }
    sessionStorage.setItem(DRAFT_KEY, JSON.stringify(d))
  } catch { /* 隐私模式 / 超额：静默降级，不影响填写 */ }
}
function clearDraft() {
  try { sessionStorage.removeItem(DRAFT_KEY) } catch { /* ignore */ }
  restorable.value = null
}
function restoreDraft() {
  const d = restorable.value
  if (!d?.state) return
  hydrated = false
  clearTimeout(hydrateTimer)
  Object.assign(s, d.state)
  step.value = d.step || 1
  quarterlyText.value = d.texts?.quarterly ?? ''
  contractAreaText.value = d.texts?.contractArea ?? ''
  // 旧暂存未预填计算面积：按当前口径回填合同面积；用户手改过的值保留
  const savedArea = d.texts?.propertyArea ?? ''
  propertyAreaText.value = savedArea || contractAreaText.value
  s.propertyArea = positiveNumber(propertyAreaText.value)
  propAreaManual = !!savedArea && savedArea !== contractAreaText.value
  restorable.value = null
  toast('已恢复上次未保存的填写')
  hydrateTimer = setTimeout(() => { hydrated = true }, 400)
}
function discardDraft() {
  clearDraft()
  toast('已清除上次未保存的填写')
}
function cancel() {
  clearDraft()
  router.push({ name: 'contracts' })
}

// 数据加载完成后再读取暂存：避免 usePage 里的默认值初始化覆盖恢复内容
const { loading, reload } = usePage(async () => {
  const [t, u, d, e, a, r, ag, fm] = await Promise.all([
    api('/tenants?page_size=200'), api('/units').catch(() => []), api('/pay-terms').catch(() => ({ items: [] })),
    api('/entities').catch(() => ({ items: [] })), api('/bank-accounts').catch(() => ({ items: [] })),
    api('/tax-rates').catch(() => ({ items: [] })), api('/agents').catch(() => []),
    api('/free-modes').catch(() => ({ items: [] })),
  ])
  tenants.value = t.items
  units.value = u
  payTermsList.value = d.items
  entities.value = e.items
  accounts.value = a.items
  taxRates.value = r.items
  agents.value = ag
  freeModes.value = fm.items
  if (freeModes.value.length && !freeModes.value.some((x: Any) => x.code === s.freeMode)) s.freeMode = freeModes.value[0].code
  if (freeModes.value.length && !freeModes.value.some((x: Any) => x.code === s.propFreeMode)) s.propFreeMode = freeModes.value[0].code
  if (payTermsList.value.length && !payTermsList.value.some((x: Any) => x.code === s.payTerms)) {
    s.payTerms = payTermsList.value[0].code
  }
  updateDepositFromDict()
  syncBillingDefaults()
  // 加载完成后才读取暂存：此时默认主体 / 账号 / 渠道已就位，恢复内容不会被默认值覆盖
  restorable.value = readDraft()
  hydrated = true
})

// 监听整份向导状态变化，停手 300ms 后写一次暂存（含步骤与三个文本输入）
let draftTimer: ReturnType<typeof setTimeout> | undefined
watch(() => [JSON.stringify(s), step.value, quarterlyText.value, propertyAreaText.value, contractAreaText.value], () => {
  if (!hydrated) return
  clearTimeout(draftTimer)
  draftTimer = setTimeout(writeDraft, 300)
})
// 关标签页 / 刷新的最后兜底：不等 300ms，立即同步写入当前内容
function flushOnLeave() { if (hydrated) writeDraft() }
onMounted(() => window.addEventListener('beforeunload', flushOnLeave))
onUnmounted(() => { clearTimeout(draftTimer); window.removeEventListener('beforeunload', flushOnLeave) })

function updateDepositFromDict() {
  const item = payTermsList.value.find((x: Any) => x.code === s.payTerms)
  if (item && item.deposit_months != null) s.depositMonths = Number(item.deposit_months)
}

watch(() => s.payTerms, updateDepositFromDict)

const shownTenants = computed(() => tenants.value.filter((t) => (!tq.value || `${t.name}${t.contact}${t.tenant_id}`.includes(tq.value)) && (!tLevel.value || t.credit_level === tLevel.value)))
const selectable = computed(() => units.value.filter((u) => !['在租', '退租中'].includes(u.unit_status)))
const errors = computed(() => validateWizard(s))
// 实时测算用：交付日完全不参与联动（不触发重算、不阻断测算、不在测算面板提示）
const quoteErrors = computed(() => validateForQuote(s))
const tenantWarn = computed(() => (!s.tenant ? '' : s.tenant.blacklist_flag ? '黑名单客户，签约前建议确认' : ['未查', '拒绝'].includes(s.tenant.kyc_status) ? `客户准入「${s.tenant.kyc_status}」，建议复核` : ''))
const depositAmount = computed(() => s.depositMonths * (s.quarterly / 3))
const currentTerm = computed(() => payTermsList.value.find((p: Any) => p.code === s.payTerms) ?? null)
const activeFreeModes = computed(() => freeModes.value.filter((m: Any) => m.is_active !== false))
const rentX = computed(() => rentFreeDays(s))
const propX = computed(() => propFreeDays(s))
const rentXLabel = computed(() => freeSpanLabel(rentX.value, s.dates.free_start || s.dates.effective_date || ''))
const propXLabel = computed(() => freeSpanLabel(propX.value, s.dates.prop_start_date || s.dates.effective_date || ''))
const rentModeLabel = computed(() => activeFreeModes.value.find((m: Any) => m.code === s.freeMode)?.label ?? s.freeMode ?? '—')
const propModeLabel = computed(() => activeFreeModes.value.find((m: Any) => m.code === s.propFreeMode)?.label ?? s.propFreeMode ?? '—')
const activeEntities = computed(() => entities.value.filter((e) => e.is_valid !== false))
const activeAccounts = computed(() => accounts.value.filter((a) => a.is_valid !== false))
const activeTaxRates = computed(() => taxRates.value.filter((t) => t.is_valid !== false))
const entityAccounts = computed(() => activeAccounts.value.filter((a) => a.entity_id === s.billing.entityId))
const selectedEntity = computed(() => activeEntities.value.find((e) => e.id === s.billing.entityId) ?? null)
const selectedTaxPoint = computed(() => {
  // 不开票 → 适用税率固定 0%；开票才按所选税率 / 主体默认税率走
  if (!s.billing.needInvoice) return 0
  if (s.billing.taxRateId) {
    const r = activeTaxRates.value.find((t) => t.id === s.billing.taxRateId)
    if (r) return Number(r.rate)
  }
  return Number(selectedEntity.value?.tax_point ?? 0)
})

function syncBillingDefaults() {
  if (!s.billing.entityId || !activeEntities.value.some((e) => e.id === s.billing.entityId)) {
    s.billing.entityId = activeEntities.value[0]?.id ?? null
  }
  const accts = entityAccounts.value
  s.billing.accountId = accts.find((a) => a.is_default)?.id ?? accts[0]?.id ?? null
  const rate = activeTaxRates.value.find((t) => Number(t.rate) === Number(selectedEntity.value?.tax_point ?? -1))
  s.billing.taxRateId = rate?.id ?? null
}
watch(() => s.billing.entityId, syncBillingDefaults)
// 切到不开票时清空已选税率（UI 固定显示 0%）；切回开票则按主体默认税率重新带出
watch(() => s.billing.needInvoice, (yes) => {
  if (!yes) s.billing.taxRateId = null
  else syncBillingDefaults()
})

function pickUnit(u: Any) {
  if (u.unit_status !== '空置') return
  const i = s.units.findIndex((x) => x.unit_id === u.unit_id)
  if (i >= 0) s.units.splice(i, 1); else s.units.push({ unit_id: u.unit_id, rent_area: u.rent_area })
}
function toggleChip(i: number) {
  const k = String(i)
  const at = s.chips.indexOf(k)
  if (at >= 0) s.chips.splice(at, 1); else s.chips.push(k)
}
function onFreeEnd() { if (isDate(s.dates.free_end ?? '')) s.dates.rent_start = nextDay(s.dates.free_end) }

// 物业到期日默认跟随租期到期日；用户手动改过则保留自定义值
watch(() => s.dates.end_date, (v, old) => {
  if (!s.dates.prop_end_date || s.dates.prop_end_date === old) s.dates.prop_end_date = v
})

// 物业起算日默认 = 租期生效日；生效日为空则留空，手动改过则保留自定义值
watch(() => s.dates.effective_date, (v) => {
  if (!v) {
    if (s.dates.prop_start_date === propStartAuto) s.dates.prop_start_date = ''
    propStartAuto = ''
    return
  }
  if (!s.dates.prop_start_date || s.dates.prop_start_date === propStartAuto) {
    s.dates.prop_start_date = v
    propStartAuto = v
  }
})

function positiveNumber(v: string): number | null {
  const n = parseFloat(String(v ?? '').replace(/[,㎡\s]/g, ''))
  return Number.isFinite(n) && n > 0 ? n : null
}
function fillPropAreaFromContract(n: number | null) {
  syncingPropArea = true
  s.propertyArea = n
  propertyAreaText.value = n != null ? String(n) : ''
  void nextTick(() => { syncingPropArea = false })
}
watch(quarterlyText, (v) => { const n = parseFloat(v.replace(/[,¥\s]/g, '')); s.quarterly = Number.isFinite(n) && n > 0 ? n : 0 })
watch(propertyAreaText, (v) => {
  if (syncingPropArea) return
  s.propertyArea = positiveNumber(v)
  propAreaManual = String(v ?? '').trim() !== ''   // 清空后再次录入合同面积可重新预填
})
watch(contractAreaText, (v) => {
  const n = positiveNumber(v)
  s.contractArea = n
  if (!propAreaManual || !String(propertyAreaText.value ?? '').trim()) fillPropAreaFromContract(n)
})

// 实时测算（防抖 300ms）：与「提交前校验」共用同一套校验，但交付日完全不参与联动
let timer: ReturnType<typeof setTimeout> | undefined
watch(() => [quoteErrors.value.join('|'), listPrice(s), s.dates.effective_date, s.dates.rent_start, s.dates.end_date, s.dates.free_start, s.dates.free_end,
  s.dates.prop_start_date, s.dates.prop_end_date, s.quarterly, s.contractArea, s.escalationPct, s.escalationBase,
  s.propertyUnitPrice, propertyArea(s), [...s.chips].join(','), totalArea(s)], () => {
  clearTimeout(timer)
  quote.value = null
  if (quoteErrors.value.length) return
  timer = setTimeout(async () => {
    quote.value = await api('/quotes/calc', { method: 'POST', body: {
      area: totalArea(s), list_price: listPrice(s).toFixed(4), effective_date: s.dates.effective_date,
      rent_start: s.dates.rent_start, end_date: s.dates.end_date,
      escalation: s.escalationPct / 100, escalation_base: s.escalationBase,
      prop_unit_price: s.propertyUnitPrice, prop_area: propertyArea(s),
      prop_start_date: s.dates.prop_start_date, prop_end_date: s.dates.prop_end_date,
      free_start: s.dates.free_start, free_end: s.dates.free_end,
      concessions: s.chips.map((i) => CONCESSION_OPTIONS[Number(i)].c) } }).catch(() => null)
  }, 300)
})
watch(() => JSON.stringify([s.billing, s.tenant?.tenant_id, s.units, s.dates, s.quarterly, s.contractArea, s.escalationPct,
  s.escalationBase, s.propertyUnitPrice, s.propertyArea, s.chips, s.payTerms, s.depositMonths,
  s.freeMode, s.propFreeMode]), () => (idem = ''))

const SOURCES = ['直客', '中介', '老客户推荐', '线上', '其他']
const sourceAgentOptions = () => [
  { value: '', label: '— 不绑定中介 —' },
  ...agents.value.filter((a) => a.is_active !== false).map((a) => ({ value: a.agent_id, label: `${a.agent}（${a.agent_id}）` })),
]
function ensureSourceAgent(v: Any) {
  if (v.source_channel === '中介' && !v.source_agent_id) throw new Error('获客渠道为「中介」时，请选择具体中介')
  if (v.source_channel !== '中介') v.source_agent_id = ''
  return v
}
async function createTenant() {
  const ok = await formAction({ title: '新增客户', sub: '公司必填信用代码；个人必填证件号（脱敏存储）；获客渠道为中介时须绑定具体中介', submit: '创建客户', wide: true, fields: [
    { key: 'name', label: '客户名称', required: true, placeholder: '如：某某科技有限公司' },
    { key: 'tenant_type', label: '客户类型', type: 'select', required: true, value: '公司', options: [{ value: '公司', label: '公司' }, { value: '个人', label: '个人' }] },
    { key: 'credit_code', label: '信用代码 / 证件号', required: true, placeholder: '统一社会信用代码或个人身份证号' },
    { key: 'contact', label: '主要联系人', placeholder: '姓名' },
    { key: 'phone', label: '联系电话', placeholder: '手机号' },
    { key: 'email', label: '邮箱', placeholder: 'name@example.com' },
    { key: 'legal_rep', label: '法定代表人', placeholder: '个体户/公司填写' },
    { key: 'industry', label: '所属行业', placeholder: '如：科技 / 零售' },
    { key: 'source_channel', label: '获客渠道', type: 'select', value: '直客', options: SOURCES.map((x) => ({ value: x, label: x })) },
    { key: 'source_agent_id', label: '获客中介（渠道=中介时必选）', type: 'select', value: '', options: sourceAgentOptions(), full: true },
  ] },
    (v) => api('/tenants', { method: 'POST', body: ensureSourceAgent(v) }).then((res) => { tenants.value.push(res); s.tenant = res; return true }), '客户已创建')
  if (ok) await reload()
}

const stepOk = computed(() => {
  if (step.value === 1) return !!(s.billing.entityId && s.billing.accountId)
  if (step.value === 2) return !!s.tenant
  if (step.value === 3) return s.units.length > 0
  if (step.value === 5) return !!(s.payTerms && s.depositMonths > 0)
  return true
})
function next() {
  if (stepOk.value) { step.value = Math.min(step.value + 1, STEPS.length); return }
  toast(step.value === 1 ? '请选择合作主体和收款账号' : step.value === 2 ? '请选择客户' : '请至少选择一个空置房号')
}

async function submit() {
  if (errors.value.length) { toast(errors.value[0]); return }
  submitting.value = true
  idem ||= crypto.randomUUID?.() ?? String(Date.now())
  const c = await run(() => api('/contracts', { method: 'POST', body: buildPayload(s), headers: { 'Idempotency-Key': idem } }))
  if (c) {
    clearDraft()
    const ok = await run(() => api(`/contracts/${encodeURIComponent(c.contract_no)}/transitions`, { method: 'POST', body: { to: 'pending_sign' } }), `合同 ${c.contract_no} 已提交送审`)
    if (ok) { await router.push({ name: 'contract-detail', params: { no: c.contract_no } }); return }
    await router.push({ name: 'contract-detail', params: { no: c.contract_no } })
  }
  submitting.value = false
}

async function saveDraft() {
  submitting.value = true
  idem ||= crypto.randomUUID?.() ?? String(Date.now())
  // Build minimal payload for draft (skip strict validation)
  const draftPayload: Any = {
    entity_id: s.billing.entityId,
    account_id: s.billing.accountId,
    tax_rate_id: s.billing.needInvoice ? s.billing.taxRateId : null,
    need_invoice: s.billing.needInvoice,
    tenant_id: s.tenant?.tenant_id,
    agent_id: s.tenant?.source_agent_id ?? null,
    units: s.units,
    escalation_rate: s.escalationPct / 100,
    escalation_base: s.escalationBase,
    rent_concessions: s.chips.map((i) => CONCESSION_OPTIONS[Number(i)]?.c).filter(Boolean),
    quarterly_rent: s.quarterly, monthly_rent: s.quarterly > 0 ? +(s.quarterly / 3).toFixed(2) : 0,
    contract_area: s.contractArea ?? null,
    prop_unit_price: s.propertyUnitPrice, prop_area: propertyArea(s), prop_price_month: propertyMonthly(s),
    rent_free_mode: s.freeMode, prop_free_mode: s.propFreeMode,
    pay_terms: s.payTerms || '押三付三',
    deposit_months: s.depositMonths ?? 3,
    is_draft: true,
  }
  // Add dates if filled
  for (const f of ALL_DATE_FIELDS) if (s.dates[f.key]) draftPayload[f.key] = s.dates[f.key]
  const c = await run(() => api('/contracts', { method: 'POST', body: draftPayload, headers: { 'Idempotency-Key': idem } }), '草稿已保存')
  if (c) {
    clearDraft()
    await router.push({ name: 'contract-detail', params: { no: c.contract_no } })
  }
  submitting.value = false
}
</script>

<template>
  <div class="main">
    <div class="pagehead">
      <div><h1>新建合同</h1><div class="sub">依次确认合作主体、客户与房源，录入不含税租金 / 物业费与日期，系统结合免租期实时测算 NER 与让利率</div></div>
      <div class="acts"><button class="btn btn-o" @click="cancel">取消</button></div>
    </div>
    <div v-if="restorable" class="card" style="border-color:var(--warn);margin-bottom:12px;padding:10px 14px;display:flex;align-items:center;gap:12px;flex-wrap:wrap">
      <span style="color:var(--warn);font-weight:500">检测到上次未保存的填写（{{ new Date(restorable.savedAt).toLocaleString() }}），是否恢复？</span>
      <button class="btn btn-p btn-s" @click="restoreDraft">恢复填写</button>
      <button class="btn btn-o btn-s" @click="discardDraft">放弃</button>
    </div>
    <div class="steps">
      <div v-for="(n, i) in STEPS" :key="n" class="st" :class="{ cur: step === i + 1, done: step > i + 1 }" style="cursor:pointer" @click="step = i + 1">
        <span class="c">{{ i + 1 }}</span><div>{{ n }}</div>
      </div>
    </div>

    <!-- 1 合作主体 -->
    <div v-show="step === 1" class="grid2o">
      <div class="card">
        <h3>第 1 步 · 合作主体</h3>
        <div class="f-grid" style="grid-template-columns:repeat(2,1fr)">
          <div>
            <label>合作主体<span class="req">*</span></label>
            <select v-model="s.billing.entityId">
              <option :value="null">— 请选择 —</option>
              <option v-for="e in activeEntities" :key="e.id" :value="e.id">{{ e.legal_entity }} · {{ e.credit_code }}</option>
            </select>
          </div>
          <div>
            <label>收款账号<span class="req">*</span></label>
            <select v-model="s.billing.accountId" :disabled="!s.billing.entityId">
              <option :value="null">— 请选择 —</option>
              <option v-for="a in entityAccounts" :key="a.id" :value="a.id">{{ a.bank }} {{ a.account_no }}</option>
            </select>
          </div>
          <div>
            <label>适用税率</label>
            <select v-model="s.billing.taxRateId" :disabled="!s.billing.needInvoice">
              <option v-if="!s.billing.needInvoice" :value="null">0%（不开票）</option>
              <template v-else>
                <option :value="null">{{ selectedEntity ? `按主体默认 ${selectedEntity.tax_point}%` : '— 请选择 —' }}</option>
                <option v-for="t in activeTaxRates" :key="t.id" :value="t.id">{{ t.label }}（{{ t.rate }}%）</option>
              </template>
            </select>
          </div>
          <div>
            <label>是否开票</label>
            <select v-model="s.billing.needInvoice">
              <option :value="true">是</option>
              <option :value="false">否</option>
            </select>
          </div>
        </div>
        <div style="font-size:11.5px;color:#8a96ad;margin-top:10px">
          合作主体、收款账号与税率均来自【基础数据】。默认开票；开票时按所选税率（未选则取主体默认税率），不开票时适用税率固定 0%、不生成税金账单。所有金额仍为不含税口径。
        </div>
        <div v-if="!activeEntities.length" class="warnbar" style="margin-top:10px">基础数据中暂无启用中的合作主体，请先到【基础数据】维护。</div>
        <div v-else-if="s.billing.needInvoice && !(selectedTaxPoint > 0)" class="warnbar" style="margin-top:10px">已选择开票，但当前税率为 0；如实际需要开票，请选择适用税率。</div>
      </div>
      <div class="card">
        <h3>本次结算信息</h3>
        <div class="dl">
          <span class="dt">合作主体</span><span class="dv">{{ selectedEntity ? `${selectedEntity.legal_entity} · ${selectedEntity.credit_code}` : '—' }}</span><span></span>
          <span class="dt">收款账号</span><span class="dv mono">{{ (entityAccounts.find((a: Any) => a.id === s.billing.accountId)?.account_no) || '—' }}</span><span></span>
          <span class="dt">开户行</span><span class="dv">{{ (entityAccounts.find((a: Any) => a.id === s.billing.accountId)?.bank) || '—' }}</span><span></span>
          <span class="dt">适用税率</span><span class="dv mono">{{ selectedTaxPoint ? `${selectedTaxPoint}%` : '0%' }}</span><span></span>
          <span class="dt">是否开票</span><span class="dv">{{ s.billing.needInvoice ? '是' : '否' }}</span><span></span>
        </div>
      </div>
    </div>

    <!-- 2 客户 -->
    <div v-show="step === 2" class="grid2o">
      <div class="card t">
        <div style="padding:12px 14px;border-bottom:1px solid var(--line)">
          <div style="display:flex;justify-content:space-between;align-items:center;margin:0 0 10px">
            <h3 style="margin:0">第 2 步 · 选择客户</h3>
            <button class="btn btn-p btn-s" @click="createTenant">＋ 新建客户</button>
          </div>
          <div class="filters" style="margin:0">
            <input v-model="tq" class="inp" style="width:200px" placeholder="搜索客户名称 / 联系人 / 编号…" />
            <select v-model="tLevel" class="sel"><option value="">等级：全部</option><option>A</option><option>B</option><option>C</option></select>
          </div>
        </div>
        <table class="tb">
          <thead><tr><th style="width:36px"></th><th>客户</th><th>类型</th><th>等级</th><th>准入</th><th>主要联系人</th><th class="num">合同</th><th class="num">未收（不含税）</th></tr></thead>
          <tbody>
            <tr v-for="t in shownTenants" :key="t.tenant_id" class="row-click" :style="s.tenant?.tenant_id === t.tenant_id ? 'background:#eef4ff' : ''" @click="s.tenant = t">
              <td><span v-if="s.tenant?.tenant_id === t.tenant_id" class="badge b-info">✓</span></td>
              <td><b>{{ t.name }}</b><div class="mono" style="color:#8a96ad;font-size:10.5px">{{ t.tenant_id }}</div></td>
              <td>{{ t.tenant_type }}</td>
              <td><span class="badge" :class="{ A: 'b-ok', B: 'b-info', C: 'b-bad' }[t.credit_level as string] ?? 'b-gray'">{{ t.credit_level }}</span></td>
              <td><span class="badge" :class="t.kyc_status === '通过' ? 'b-ok' : 'b-warn'">{{ t.kyc_status }}</span></td>
              <td>{{ t.contact || '—' }}</td><td class="num">{{ t.contract_count }}</td><td class="num">{{ fmtMoney(t.outstanding) }}</td>
            </tr>
            <tr v-if="!shownTenants.length"><td colspan="8" class="empty">{{ loading ? '载入中…' : '没有符合条件的客户，可点击右上角「新建客户」' }}</td></tr>
          </tbody>
        </table>
      </div>
      <div class="card">
        <h3>已选客户 · {{ s.tenant?.name ?? '未选择' }}</h3>
        <div v-if="s.tenant" class="dl">
          <span class="dt">客户编号</span><span class="dv mono">{{ s.tenant.tenant_id }}</span><span></span>
          <span class="dt">类型 / 信用代码</span><span class="dv mono">{{ s.tenant.tenant_type }} · {{ s.tenant.credit_code || s.tenant.id_no || '—' }}</span><span></span>
          <span class="dt">法定代表人</span><span class="dv">{{ s.tenant.legal_rep || '—' }}</span><span></span>
          <span class="dt">准入结论</span><span class="dv">{{ s.tenant.kyc_status }}</span><span class="badge" :class="s.tenant.blacklist_flag ? 'b-bad' : (['未查','拒绝'].includes(s.tenant.kyc_status) ? 'b-warn' : 'b-ok')">{{ s.tenant.blacklist_flag ? '黑名单' : (['未查','拒绝'].includes(s.tenant.kyc_status) ? '未准入' : '可签约') }}</span>
          <span class="dt">主要联系人</span><span class="dv">{{ s.tenant.contact || '—' }} {{ s.tenant.phone }}</span><span></span>
          <span class="dt">获客渠道 / 成交渠道</span><span class="dv">{{ s.tenant.source_channel || '—' }}<span v-if="s.tenant.source_agent_name"> · {{ s.tenant.source_agent_name }}（{{ s.tenant.source_agent_id }}）</span></span><span></span>
          <span class="dt">未收合计（不含税）</span><span class="dv mono">{{ fmtMoney(s.tenant.outstanding) }}</span><span></span>
        </div>
        <div v-else class="empty">点击左侧客户行选择</div>
        <div v-if="tenantWarn" class="warnbar" style="margin-top:10px">{{ tenantWarn }}</div>
        <div v-else-if="s.tenant?.outstanding > 0" class="warnbar" style="margin-top:10px">该客户有未收款项，签约前建议清欠或走特批。</div>
      </div>
    </div>

    <!-- 3 房源 -->
    <div v-show="step === 3" class="grid2o">
      <div class="card t">
        <div style="padding:12px 14px;border-bottom:1px solid var(--line)"><h3 style="margin:0">第 3 步 · 选择房源</h3></div>
        <table class="tb">
          <thead><tr><th style="width:36px"></th><th>房号</th><th>楼层</th><th class="num">计租面积</th><th>状态</th></tr></thead>
          <tbody>
            <tr v-for="u in selectable" :key="u.unit_id" :class="{ 'row-click': u.unit_status === '空置' }" :style="s.units.some((x) => x.unit_id === u.unit_id) ? 'background:#eef4ff' : u.unit_status !== '空置' ? 'color:#8a96ad' : ''"
              :title="u.unit_status !== '空置' ? '锁定 / 整备中的房号须先在出租矩阵解除后方可签约' : ''" @click="pickUnit(u)">
              <td><span v-if="s.units.some((x) => x.unit_id === u.unit_id)" class="badge b-info">✓</span><span v-else-if="u.unit_status !== '空置'" class="badge b-gray">✕</span></td>
              <td class="mono">{{ u.unit_id }}</td><td>{{ u.floor_num }} 层</td><td class="num">{{ fmtArea(u.rent_area) }}</td>
              <td><span class="badge" :class="u.unit_status === '空置' ? 'b-gray' : 'b-info'">{{ u.unit_status }}</span></td>
            </tr>
            <tr v-if="!selectable.length"><td colspan="5" class="empty">没有可签约的房源（或当前角色无权查看房源）</td></tr>
          </tbody>
        </table>
      </div>
      <div class="card">
        <h3>已选房号（{{ s.units.length }}）</h3>
        <div v-for="u in s.units" :key="u.unit_id" style="display:flex;align-items:center;gap:8px;background:#eef4ff;border-radius:8px;padding:10px 12px;margin-bottom:10px">
          <span class="mono" style="font-weight:700">{{ u.unit_id }}</span><span style="font-size:12px;color:#5b6673">{{ fmtArea(u.rent_area) }} ㎡</span>
          <span class="lnk" style="margin-left:auto" @click="pickUnit({ ...u, unit_status: '空置' })">移除</span>
        </div>
        <div class="dl"><span class="dt">合计计租面积</span><span class="dv mono">{{ fmtArea(totalArea(s)) }} ㎡</span><span></span></div>
      </div>
    </div>

    <!-- 4 日期 -->
    <div v-show="step === 4" class="card">
      <h3>第 4 步 · 日期</h3>
      <h4 style="margin:14px 0 8px;font-size:13px;color:var(--brand)">合同期限</h4>
      <div class="f-grid" style="grid-template-columns:repeat(3,1fr)">
        <div v-for="f in TERM_DATES" :key="f.key">
          <label>{{ f.label }}<span v-if="f.required" class="req">*</span></label>
          <input v-model="s.dates[f.key]" type="date" />
        </div>
      </div>
      <div style="border-top:1px dashed var(--line);margin:14px 0 10px"></div>
      <h4 style="margin:0 0 8px;font-size:13px;color:var(--brand)">租赁期限</h4>
      <div class="f-grid" style="grid-template-columns:repeat(3,1fr)">
        <div v-for="f in LEASE_DATES" :key="f.key">
          <label>{{ f.label }}<span v-if="f.required" class="req">*</span></label>
          <input v-model="s.dates[f.key]" type="date" @change="f.key === 'free_end' && onFreeEnd()" />
        </div>
      </div>
      <div style="border-top:1px dashed var(--line);margin:14px 0 10px"></div>
      <h4 style="margin:0 0 8px;font-size:13px;color:var(--brand)">物业期限</h4>
      <div class="f-grid" style="grid-template-columns:repeat(3,1fr)">
        <div v-for="f in PROP_TERM_DATES" :key="f.key">
          <label>{{ f.label }}<span v-if="f.required" class="req">*</span></label>
          <input v-model="s.dates[f.key]" type="date" />
        </div>
      </div>
      <div style="font-size:11.5px;color:#8a96ad;margin-top:10px">填写免租日止后，起租日自动取次日；物业起算日为必填，默认跟随生效日，手动修改后保留自定义值。其余日期仍在合同详情中保留，日期链由服务端在提交时校验。</div>
    </div>

    <!-- 5 租金与优惠 -->
    <div v-show="step === 5" class="grid2o">
      <div class="card">
        <h3>第 5 步 · 租金与优惠</h3>
        <h4 style="margin:14px 0 8px;font-size:13px;color:var(--brand)">租金</h4>
        <div class="f-grid">
          <div><label>季度租金（元/季，不含税）<span class="req">*</span></label><input v-model="quarterlyText" inputmode="decimal" placeholder="如 114062.5" /></div>
          <div><label>计租面积（㎡，房源带入不可修改）</label><input :value="fmtArea(totalArea(s))" readonly /></div>
          <div><label>合同面积（㎡）</label><input v-model="contractAreaText" inputmode="decimal" placeholder="手动输入，如 168" /></div>
          <div><label>每年递增（%）</label><input v-model.number="s.escalationPct" inputmode="decimal" placeholder="如 5" /></div>
          <div><label>递增基数</label><select v-model="s.escalationBase"><option>上一年度租金</option><option>首年租金</option></select></div>
          <div><label>免租期 X（按第 4 步免租期日期自动计算）</label><input :value="rentXLabel" readonly /></div>
          <div><label>免租处理方式（字典维护）</label>
            <select v-model="s.freeMode">
              <option v-for="m in activeFreeModes" :key="m.code" :value="m.code">{{ m.label }}</option>
            </select>
          </div>
          <div class="full">
            <label>付款方式 / 押金<span class="req">*</span></label>
            <div style="display:flex;gap:10px;align-items:center;margin-top:6px">
              <select v-model="s.payTerms" style="flex:1">
                <option v-for="p in payTermsList" :key="p.code" :value="p.code">{{ p.code }}（押{{ p.deposit_months }}付{{ p.cycle_months }}）</option>
              </select>
              <span style="white-space:nowrap;font-size:11.5px;color:#8a96ad">押金（不含税）= {{ s.depositMonths }} 个月 × 月租金（不含税，{{ fmtMoney(s.quarterly / 3) }}）</span>
              <span class="mono">{{ fmtMoney(depositAmount) }}</span>
              <span v-if="currentTerm" class="badge b-info">每 {{ currentTerm.cycle_months }} 个月一期</span>
            </div>
          </div>
        </div>
        <div style="border-top:1px dashed var(--line);margin:14px 0 10px"></div>
        <h4 style="margin:0 0 8px;font-size:13px;color:var(--brand)">物业费</h4>
        <div class="f-grid">
          <div><label>物业费（元/㎡·月，不含税）</label><input v-model.number="s.propertyUnitPrice" inputmode="decimal" placeholder="默认 8" /></div>
          <div>
            <label>计算面积（㎡）</label>
            <input v-model="propertyAreaText" inputmode="decimal" :placeholder="s.contractArea ? String(s.contractArea) : ''" />
            <div style="font-size:11.5px;color:#8a96ad;margin-top:4px">默认与合同面积一致，可手动修改。</div>
          </div>
          <div><label>月物业费（不含税，自动计算）</label><input :value="fmtMoney(propertyMonthly(s))" readonly /></div>
          <div><label>免租期 X（= 生效日 − 物业起算日）</label><input :value="propXLabel" readonly /></div>
          <div><label>免租处理方式（与租金独立）</label>
            <select v-model="s.propFreeMode">
              <option v-for="m in activeFreeModes" :key="m.code" :value="m.code">{{ m.label }}</option>
            </select>
          </div>
        </div>
        <div style="border-top:1px dashed var(--line);margin:14px 0 10px"></div>
        <h4 style="margin:0 0 8px;font-size:13px;color:var(--brand)">应收计划</h4>
        <div style="font-size:11.5px;color:#5b6673;line-height:1.75;background:#f7f9fc;border-radius:8px;padding:9px 12px">
          租金应收：第 4 步「生效日 ~ 到期日」，按 <b>{{ rentXLabel }}</b> · {{ rentModeLabel }} 生成期次；
          物业费应收：第 4 步「物业起算日 ~ 物业到期日」，按 <b>{{ propXLabel }}</b> · {{ propModeLabel }} 独立生成期次。
          X 按日历月展示、按天计算；「前 / 后 X 不付」将对应期次金额置 0，「平摊到每个月」把减免额摊到各期。生成收款计划在合同详情执行。
        </div>
        <div style="border-top:1px dashed var(--line);margin:14px 0 10px"></div>
        <h4 style="margin:0 0 8px;font-size:13px;color:var(--brand)">优惠方式</h4>
        <div class="f-grid">
          <div class="full">
            <label>优惠方式（可多选，先免后折）</label>
            <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:6px">
              <span v-for="(o, i) in CONCESSION_OPTIONS" :key="o.label" class="chip" :class="{ on: s.chips.includes(String(i)) }" style="cursor:pointer" @click="toggleChip(i)">{{ o.label }}</span>
            </div>
            <div style="font-size:11.5px;color:#8a96ad;margin-top:7px;line-height:1.6">
              租金应收取第 4 步「生效日 ~ 到期日」；免租期取「免租期起 / 止」，计入应收后按所属租赁年日单价逐日折让抵扣，填了日期即忽略「起租免租 N 个月」标签。默认免租不免物业费，勾选「物业减免」后免租期内同时免物业费；物业期间取第 4 步物业起算日（默认生效日）/ 到期日。
            </div>
          </div>
        </div>
      </div>
      <div class="calc">
        <h3 style="margin-top:0">实时测算</h3>
        <div style="font-size:11.5px;color:#8a96ad;margin-bottom:8px;line-height:1.6">齐备条件：生效日 · 到期日 · 起租日 · 起算日 · 季度租金 · 合同面积 · 物业费 · 计算面积</div>
        <template v-if="quoteErrors.length">
          <div class="empty" style="color:var(--warn)">请先补齐以下必填项，齐备后自动测算：</div>
          <div style="font-size:12.5px;line-height:2.2">
            <div v-for="e in quoteErrors" :key="e"><span class="badge b-bad">✕</span> {{ e }}</div>
          </div>
        </template>
        <template v-else-if="quote">
          <div class="row"><span>月租金（不含税）</span><b class="mono">{{ fmtMoney(quote.monthly_rent) }}</b></div>
          <div class="row"><span>月物业费（不含税）</span><span class="mono">{{ fmtMoney(quote.prop_monthly) }}</span></div>
          <div style="border-top:1px dashed var(--line);margin:9px 0"></div>
          <div class="row"><span>租金应收（不含税）</span><span class="mono">{{ fmtMoney(quote.rent_receivable) }}</span></div>
          <div class="row"><span>租金折让（不含税）</span><span class="mono" style="color:var(--warn)">−{{ fmtMoney(quote.rent_concession) }}</span></div>
          <div v-if="quote.free_rent_days > 0" class="row"><span>其中：免租期 {{ quote.free_rent_days }} 天</span><span class="mono" style="color:var(--warn)">−{{ fmtMoney(quote.free_rent_amount) }}</span></div>
          <div class="row"><span>物业费应收（不含税）</span><span class="mono">{{ fmtMoney(quote.prop_receivable) }}</span></div>
          <div v-if="quote.prop_concession > 0" class="row"><span>其中：物业减免（免租期内）</span><span class="mono" style="color:var(--warn)">−{{ fmtMoney(quote.prop_concession) }}</span></div>
          <div style="border-top:1px dashed var(--line);margin:9px 0"></div>
          <div class="row"><span>全周期应收（不含税）</span><b class="mono">{{ fmtMoney(quote.total_receivable) }}</b></div>
          <div class="row"><span>让利合计（不含税）</span><span class="mono" style="color:var(--warn)">−{{ fmtMoney(quote.total_concession) }}</span></div>
          <div class="row"><span>折后合计（不含税）</span><b class="mono">{{ fmtMoney(quote.net_total) }}</b></div>
          <div class="ner"><div style="font-size:11px;color:#5b6673">净有效单价 NER（仅租金口径）</div><div class="v">¥{{ Number(quote.ner).toFixed(2) }} <span style="font-size:11px;font-weight:400">元/㎡/天</span></div></div>
          <div v-if="quote.warn" class="warnbar">{{ quote.warn }}</div>
          <div style="border-top:1px dashed var(--line);margin:10px 0"></div>
          <div style="font-size:11.5px;color:#8a96ad;margin-bottom:4px">分年租金应收（不含税）</div>
          <div v-for="y in quote.yearly" :key="y.year" class="row"><span>第 {{ y.year }} 年</span><span class="mono">{{ fmtMoney(y.gross) }}</span></div>
        </template>
        <div v-else class="empty">必填项齐备，正在测算；物业费与免租期会自动计入</div>
      </div>
    </div>

    <!-- 6 确认 -->
    <div v-show="step === 6" class="grid2o">
      <div class="card">
        <h3>第 6 步 · 确认提交</h3>
        <div class="dl">
          <span class="dt">合作主体 / 收款账号</span><span class="dv">{{ selectedEntity?.legal_entity || '—' }} · {{ (entityAccounts.find((a: Any) => a.id === s.billing.accountId)?.account_no) || '—' }}</span><span></span>
          <span class="dt">适用税率 / 是否开票</span><span class="dv">{{ selectedTaxPoint ? `${selectedTaxPoint}%` : '0%' }} · {{ s.billing.needInvoice ? '是' : '否' }}</span><span></span>
          <span class="dt">客户</span><span class="dv">{{ s.tenant ? `${s.tenant.name}（${s.tenant.tenant_id} · ${s.tenant.credit_level} 级）` : '—' }}</span><span></span>
          <span class="dt">成交渠道</span><span class="dv">{{ s.tenant?.source_agent_name ? `${s.tenant.source_agent_name}（${s.tenant.source_agent_id}）` : '直客（不计佣）' }}</span><span></span>
          <span class="dt">房号</span><span class="dv mono">{{ s.units.map((u) => u.unit_id).join('、') || '—' }}</span><span></span>
          <span class="dt">合同面积 / 计租面积（㎡）</span><span class="dv mono">{{ s.contractArea ? fmtArea(s.contractArea) : '—' }} / {{ fmtArea(totalArea(s)) }}</span><span></span>
          <span class="dt">租期</span><span class="dv mono">{{ s.dates.rent_start || '—' }} ~ {{ s.dates.end_date || '—' }}</span><span></span>
          <span class="dt">免租期</span><span class="dv mono">{{ s.dates.free_start || '—' }} ~ {{ s.dates.free_end || '—' }}</span><span></span>
          <span class="dt">物业期间</span><span class="dv mono">{{ s.dates.prop_start_date || '—' }} ~ {{ s.dates.prop_end_date || s.dates.end_date || '—' }}</span><span></span>
          <span class="dt">物业费 / 计算面积</span><span class="dv mono">{{ s.propertyUnitPrice ? `${fmtMoney(s.propertyUnitPrice)} 元/㎡·月` : '—' }} · {{ fmtArea(propertyArea(s)) }} ㎡（月费 {{ fmtMoney(propertyMonthly(s)) }}）</span><span></span>
          <span class="dt">租金免租</span><span class="dv mono">{{ rentXLabel }} · {{ rentModeLabel }}</span><span></span>
          <span class="dt">物业免租</span><span class="dv mono">{{ propXLabel }} · {{ propModeLabel }}</span><span></span>
          <span class="dt">递增 / 优惠</span><span class="dv mono">{{ s.escalationPct ? `每年 ${s.escalationPct}%（${s.escalationBase}）` : '无递增' }} · {{ s.chips.map((i) => CONCESSION_OPTIONS[Number(i)].label).join('、') || '无优惠' }}</span><span></span>
          <span class="dt">月租金 / 月物业费（不含税）</span><span class="dv mono">{{ quote ? `${fmtMoney(quote.monthly_rent)} / ${fmtMoney(quote.prop_monthly)}` : '—' }}</span><span></span>
          <span class="dt">全周期应收 / 折后合计（不含税）</span><span class="dv mono">{{ quote ? `${fmtMoney(quote.total_receivable)} / ${fmtMoney(quote.net_total)}` : '—' }}</span><span></span>
          <span class="dt">NER / 让利率</span><span class="dv mono">{{ quote ? `¥${Number(quote.ner).toFixed(2)} · ${(quote.concession_rate * 100).toFixed(1)}%` : '—' }}</span><span v-if="quote?.warn" class="badge b-warn">＞8% 待复核</span><span v-else></span>
          <span class="dt">付款 / 押金（不含税）</span><span class="dv mono">{{ s.payTerms }}（押{{ s.depositMonths }}付{{ currentTerm?.cycle_months ?? 1 }}）· 押金 {{ fmtMoney(depositAmount) }}</span><span></span>
        </div>
      </div>
      <div class="card">
        <h3>提交前校验</h3>
        <div style="font-size:12.5px;line-height:2.2">
          <template v-if="errors.length"><div v-for="e in errors" :key="e"><span class="badge b-bad">✕</span> {{ e }}</div></template>
          <div v-else><span class="badge b-ok">✓</span> 必填项齐备</div>
          <div v-if="quote?.warn"><span class="badge b-warn">⚠</span> {{ quote.warn }}（标记复核，不阻断）</div>
        </div>
        <div style="border-top:1px dashed var(--line);margin:12px 0"></div>
        <div style="display:flex;flex-direction:column;gap:8px">
          <button class="btn btn-o" style="width:100%;padding:9px" :disabled="submitting" @click="saveDraft">保存草稿</button>
          <button class="btn btn-p" style="width:100%;padding:9px" :disabled="submitting || !!errors.length" @click="submit">提交并送审（草稿 → 待签约）</button>
        </div>
        <div style="font-size:11.5px;color:#8a96ad;margin-top:8px">保存草稿后可继续编辑；提交并送审后合同号正式生效。</div>
      </div>
    </div>

    <div class="wiz-foot" style="display:flex;align-items:center;margin-top:14px">
      <button class="btn btn-o" :disabled="step === 1" @click="step--">← 上一步</button>
      <div style="margin:0 auto;font-size:11.5px;color:#8a96ad">
        <button class="btn btn-o btn-s" :disabled="submitting" @click="saveDraft" style="margin-right:12px">保存</button>
        当前第 {{ step }} 步 / 共 {{ STEPS.length }} 步 · {{ STEPS[step - 1] }}
      </div>
      <button v-if="step < STEPS.length" class="btn btn-p" @click="next">下一步：{{ STEPS[step] }} →</button>
      <button v-else class="btn btn-o" :disabled="submitting" @click="saveDraft">保存</button>
    </div>
  </div>
</template>
