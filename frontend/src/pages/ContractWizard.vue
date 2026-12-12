<script setup lang="ts">
// 新建合同向导：客户 → 房源 → 租期与日期 → 租金与优惠（实时测算）→ 确认提交并送审
import { computed, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '../api/client'
import { run, usePage } from '../composables/usePage'
import { confirmBox, formAction, toast } from '../stores/dialog'
import { fmtArea, fmtMoney, todayLocal } from '../lib/format'
import { CONCESSION_OPTIONS, DATE_FIELDS, buildPayload, listPrice, nextDay, totalArea, validateWizard, type WizardState } from '../lib/wizard'
import { isDate, type Any } from '../lib/forms'

const router = useRouter()
const STEPS = ['客户', '房源', '租期与日期', '租金与优惠', '确认']
const step = ref(1)
const tenants = ref<Any[]>([])
const units = ref<Any[]>([])
const payTermsList = ref<Any[]>([])
const tq = ref('')
const tLevel = ref('')
const s = reactive<WizardState>({ tenant: null, units: [], dates: { sign_date: todayLocal() }, quarterly: 0, escalationPct: 0, escalationBase: '上一年度租金', chips: [], freeMode: '', payTerms: '押三付三', depositMonths: 3 })
const quarterlyText = ref('')
const quote = ref<Any | null>(null)
const submitting = ref(false)
let idem = ''

const { loading, reload } = usePage(async () => {
  const [t, u, d] = await Promise.all([api('/tenants?page_size=200'), api('/units').catch(() => []), api('/dict-items?type_code=pay_terms').catch(() => ({ items: [] }))])
  tenants.value = t.items
  units.value = u
  payTermsList.value = d.items
  if (payTermsList.value.length && !payTermsList.value.some((x: Any) => x.code === s.payTerms)) {
    s.payTerms = payTermsList.value[0].code
  }
  updateDepositFromDict()
})

function updateDepositFromDict() {
  const item = payTermsList.value.find((x: Any) => x.code === s.payTerms)
  if (item && item.deposit_months != null) s.depositMonths = Number(item.deposit_months)
}

watch(() => s.payTerms, updateDepositFromDict)

const shownTenants = computed(() => tenants.value.filter((t) => (!tq.value || `${t.name}${t.contact}${t.tenant_id}`.includes(tq.value)) && (!tLevel.value || t.credit_level === tLevel.value)))
const selectable = computed(() => units.value.filter((u) => !['在租', '退租中'].includes(u.unit_status)))
const errors = computed(() => validateWizard(s))
const tenantWarn = computed(() => (!s.tenant ? '' : s.tenant.blacklist_flag ? '黑名单客户，签约前建议确认' : ['未查', '拒绝'].includes(s.tenant.kyc_status) ? `客户准入「${s.tenant.kyc_status}」，建议复核` : ''))
const depositAmount = computed(() => s.depositMonths * (s.quarterly / 3))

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

watch(quarterlyText, (v) => { const n = parseFloat(v.replace(/[,¥\s]/g, '')); s.quarterly = Number.isFinite(n) && n > 0 ? n : 0 })

// 实时测算（防抖 300ms）
let timer: ReturnType<typeof setTimeout> | undefined
watch(() => [listPrice(s), s.dates.rent_start, s.dates.end_date, s.escalationPct, [...s.chips].join(','), totalArea(s)], () => {
  clearTimeout(timer)
  quote.value = null
  if (!(listPrice(s) > 0) || !isDate(s.dates.rent_start ?? '') || !isDate(s.dates.end_date ?? '')) return
  timer = setTimeout(async () => {
    quote.value = await api('/quotes/calc', { method: 'POST', body: {
      area: totalArea(s), list_price: listPrice(s).toFixed(4), rent_start: s.dates.rent_start, end_date: s.dates.end_date,
      escalation: s.escalationPct / 100, concessions: s.chips.map((i) => CONCESSION_OPTIONS[Number(i)].c) } }).catch(() => null)
  }, 300)
})
// 付款方式联动更新押金月数
watch(() => s.payTerms, (code) => {
  const found = payTermsList.value.find((p: Any) => p.code === code)
  if (found) s.depositMonths = Number(found.deposit_months)
})
watch(() => JSON.stringify([s.tenant?.tenant_id, s.units, s.dates, s.quarterly, s.escalationPct, s.chips, s.payTerms, s.depositMonths]), () => (idem = ''))

async function createTenant() {
  const ok = await formAction({ title: '新增客户', sub: '公司必填信用代码；个人必填证件号（脱敏存储）', submit: '创建客户', wide: true, fields: [
    { key: 'name', label: '客户名称', required: true, placeholder: '如：某某科技有限公司' },
    { key: 'tenant_type', label: '客户类型', type: 'select', required: true, value: '公司', options: [{ value: '公司', label: '公司' }, { value: '个人', label: '个人' }] },
    { key: 'credit_code', label: '信用代码 / 证件号', required: true, placeholder: '统一社会信用代码或个人身份证号' },
    { key: 'contact', label: '主要联系人', placeholder: '姓名' },
    { key: 'phone', label: '联系电话', placeholder: '手机号' },
    { key: 'email', label: '邮箱', placeholder: 'name@example.com' },
    { key: 'legal_rep', label: '法定代表人', placeholder: '个体户/公司填写' },
    { key: 'industry', label: '所属行业', placeholder: '如：科技 / 零售' },
    { key: 'source_channel', label: '来源渠道', placeholder: '如：中介 / 自拓' },
  ] },
    (v) => api('/tenants', { method: 'POST', body: v }).then((res) => { tenants.value.push(res); s.tenant = res; return true }), '客户已创建')
  if (ok) await reload()
}

const stepOk = computed(() => {
  if (step.value === 1) return !!s.tenant
  if (step.value === 2) return s.units.length > 0
  if (step.value === 4) return !!(s.payTerms && s.depositMonths > 0)
  return true
})
function next() { if (stepOk.value) step.value = Math.min(step.value + 1, 5); else toast(step.value === 1 ? '请选择客户' : '请至少选择一个空置房号') }

async function submit() {
  if (errors.value.length) { toast(errors.value[0]); return }
  submitting.value = true
  idem ||= crypto.randomUUID?.() ?? String(Date.now())
  const c = await run(() => api('/contracts', { method: 'POST', body: buildPayload(s), headers: { 'Idempotency-Key': idem } }))
  if (c) {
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
    tenant_id: s.tenant?.tenant_id,
    units: s.units,
    escalation_rate: s.escalationPct / 100,
    rent_concessions: s.chips.map((i) => CONCESSION_OPTIONS[Number(i)]?.c).filter(Boolean),
    monthly_rent: s.quarterly > 0 ? +(s.quarterly / 3).toFixed(2) : 0,
    rent_free_mode: s.freeMode,
    pay_terms: s.payTerms || '押三付三',
    deposit_months: s.depositMonths ?? 3,
    is_draft: true,
  }
  // Add dates if filled
  for (const f of DATE_FIELDS) if (s.dates[f.key]) draftPayload[f.key] = s.dates[f.key]
  const c = await run(() => api('/contracts', { method: 'POST', body: draftPayload, headers: { 'Idempotency-Key': idem } }), '草稿已保存')
  if (c) {
    await router.push({ name: 'contract-detail', params: { no: c.contract_no } })
  }
  submitting.value = false
}
</script>

<template>
  <div class="main">
    <div class="pagehead">
      <div><h1>新建合同</h1><div class="sub">依次选择客户、房源，录入日期与租金，系统实时测算 NER 与让利率</div></div>
      <div class="acts"><button class="btn btn-o" @click="router.push({ name: 'contracts' })">取消</button></div>
    </div>
    <div class="steps">
      <div v-for="(n, i) in STEPS" :key="n" class="st" :class="{ cur: step === i + 1, done: step > i + 1 }" style="cursor:pointer" @click="step = i + 1">
        <span class="c">{{ i + 1 }}</span><div>{{ n }}</div>
      </div>
    </div>

    <!-- 1 客户 -->
    <div v-show="step === 1" class="grid2o">
      <div class="card t">
        <div style="padding:12px 14px;border-bottom:1px solid var(--line)">
          <div style="display:flex;justify-content:space-between;align-items:center;margin:0 0 10px">
            <h3 style="margin:0">第 1 步 · 选择客户</h3>
            <button class="btn btn-p btn-s" @click="createTenant">＋ 新建客户</button>
          </div>
          <div class="filters" style="margin:0">
            <input v-model="tq" class="inp" style="width:200px" placeholder="搜索客户名称 / 联系人 / 编号…" />
            <select v-model="tLevel" class="sel"><option value="">等级：全部</option><option>A</option><option>B</option><option>C</option></select>
          </div>
        </div>
        <table class="tb">
          <thead><tr><th style="width:36px"></th><th>客户</th><th>类型</th><th>等级</th><th>准入</th><th>主要联系人</th><th class="num">合同</th><th class="num">未收</th></tr></thead>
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
          <span class="dt">未收合计</span><span class="dv mono">{{ fmtMoney(s.tenant.outstanding) }}</span><span></span>
        </div>
        <div v-else class="empty">点击左侧客户行选择</div>
        <div v-if="tenantWarn" class="warnbar" style="margin-top:10px">{{ tenantWarn }}</div>
        <div v-else-if="s.tenant?.outstanding > 0" class="warnbar" style="margin-top:10px">该客户有未收款项，签约前建议清欠或走特批。</div>
      </div>
    </div>

    <!-- 2 房源 -->
    <div v-show="step === 2" class="grid2o">
      <div class="card t">
        <div style="padding:12px 14px;border-bottom:1px solid var(--line)"><h3 style="margin:0">第 2 步 · 选择房源</h3></div>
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

    <!-- 3 日期 -->
    <div v-show="step === 3" class="card">
      <h3>第 3 步 · 租期与日期</h3>
      <div class="f-grid" style="grid-template-columns:repeat(3,1fr)">
        <div v-for="f in DATE_FIELDS" :key="f.key">
          <label>{{ f.label }}<span v-if="f.required" class="req">*</span></label>
          <input v-model="s.dates[f.key]" type="date" @change="f.key === 'free_end' && onFreeEnd()" />
        </div>
        <div><label>免租性质 / 追回口径</label><input v-model="s.freeMode" placeholder="如：组合 · 按比例追回" /></div>
      </div>
      <div style="font-size:11.5px;color:#8a96ad;margin-top:10px">填写免租期止后，起租日自动取次日；日期链（签约 ≤ 生效 ≤ 交付、到期日 ＞ 起租日）由服务端在提交时校验。</div>
    </div>

    <!-- 4 租金与优惠 -->
    <div v-show="step === 4" class="grid2o">
      <div class="card">
        <h3>第 4 步 · 租金与优惠</h3>
        <div class="f-grid">
          <div><label>季度租金（元/季，不含税）<span class="req">*</span></label><input v-model="quarterlyText" inputmode="decimal" placeholder="如 114062.5" /></div>
          <div><label>付款方式</label><select v-model="s.payTerms"><option v-for="pt in payTermsList" :key="pt.code" :value="pt.code">{{ pt.code }}（押{{ pt.deposit_months }}付{{ pt.cycle_months }}）</option></select></div>
          <div><label>押金月数</label><input :value="s.depositMonths" readonly /></div>
          <div><label>押金金额（元）</label><input :value="fmtMoney(depositAmount)" readonly /></div>
          <div><label>计租面积（㎡）</label><input :value="fmtArea(totalArea(s))" readonly /></div>
          <div><label>每年递增（%）</label><input v-model.number="s.escalationPct" inputmode="decimal" placeholder="如 5" /></div>
          <div><label>递增基数</label><select v-model="s.escalationBase"><option>上一年度租金</option><option>首年租金</option></select></div>
          <div class="full">
            <label>付款方式 / 押金<span class="req">*</span></label>
            <div style="display:flex;gap:10px;align-items:center;margin-top:6px">
              <select v-model="s.payTerms" style="flex:1">
                <option v-for="p in payTermsList" :key="p.code" :value="p.code">{{ p.label }}</option>
              </select>
              <span style="white-space:nowrap;color:#8a96ad">押金 = {{ s.depositMonths }} 个月租金</span>
              <span class="mono">{{ quote ? fmtMoney(quote.monthly_rent * s.depositMonths) : '—' }}</span>
            </div>
          </div>
          <div class="full">
            <label>优惠方式（可多选，先免后折）</label>
            <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:6px">
              <span v-for="(o, i) in CONCESSION_OPTIONS" :key="o.label" class="chip" :class="{ on: s.chips.includes(String(i)) }" style="cursor:pointer" @click="toggleChip(i)">{{ o.label }}</span>
            </div>
          </div>
        </div>
      </div>
      <div class="calc">
        <h3 style="margin-top:0">实时测算</h3>
        <template v-if="quote">
          <div class="row"><span>月租金</span><b class="mono">{{ fmtMoney(quote.monthly_rent) }}</b></div>
          <div class="row"><span>全周期应收</span><span class="mono">{{ fmtMoney(quote.total_receivable) }}</span></div>
          <div class="row"><span>让利合计</span><span class="mono" style="color:var(--warn)">−{{ fmtMoney(quote.total_concession) }}</span></div>
          <div class="ner"><div style="font-size:11px;color:#5b6673">净有效单价 NER</div><div class="v">¥{{ Number(quote.ner).toFixed(2) }} <span style="font-size:11px;font-weight:400">元/㎡/天</span></div></div>
          <div v-if="quote.warn" class="warnbar">{{ quote.warn }}</div>
          <div style="border-top:1px dashed var(--line);margin:10px 0"></div>
          <div style="font-size:11.5px;color:#8a96ad;margin-bottom:4px">分年净应收</div>
          <div v-for="y in quote.yearly" :key="y.year" class="row"><span>第 {{ y.year }} 年</span><span class="mono">{{ fmtMoney(y.gross) }}</span></div>
        </template>
        <div v-else class="empty">选好房号、填写起租日 / 到期日与季度租金后自动测算</div>
      </div>
    </div>

    <!-- 5 确认 -->
    <div v-show="step === 5" class="grid2o">
      <div class="card">
        <h3>第 5 步 · 确认提交</h3>
        <div class="dl">
          <span class="dt">客户</span><span class="dv">{{ s.tenant ? `${s.tenant.name}（${s.tenant.tenant_id} · ${s.tenant.credit_level} 级）` : '—' }}</span><span></span>
          <span class="dt">房号</span><span class="dv mono">{{ s.units.map((u) => u.unit_id).join('、') || '—' }} · {{ fmtArea(totalArea(s)) }} ㎡</span><span></span>
          <span class="dt">租期</span><span class="dv mono">{{ s.dates.rent_start || '—' }} ~ {{ s.dates.end_date || '—' }}</span><span></span>
          <span class="dt">递增 / 优惠</span><span class="dv mono">{{ s.escalationPct ? `每年 ${s.escalationPct}%` : '无递增' }} · {{ s.chips.map((i) => CONCESSION_OPTIONS[Number(i)].label).join('、') || '无优惠' }}</span><span></span>
          <span class="dt">月租金 / 全周期应收</span><span class="dv mono">{{ quote ? `${fmtMoney(quote.monthly_rent)} / ${fmtMoney(quote.total_receivable)}` : '—' }}</span><span></span>
          <span class="dt">NER / 让利率</span><span class="dv mono">{{ quote ? `¥${Number(quote.ner).toFixed(2)} · ${(quote.concession_rate * 100).toFixed(1)}%` : '—' }}</span><span v-if="quote?.warn" class="badge b-warn">＞8% 待复核</span><span v-else></span>
          <span class="dt">付款 / 押金</span><span class="dv mono">{{ s.payTerms }} · {{ s.depositMonths }}个月 · {{ quote ? fmtMoney(quote.monthly_rent * s.depositMonths) : '—' }}</span><span></span>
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
        当前第 {{ step }} 步 / 共 5 步 · {{ STEPS[step - 1] }}
      </div>
      <button v-if="step < 5" class="btn btn-p" @click="next">下一步：{{ STEPS[step] }} →</button>
      <button v-else class="btn btn-o" :disabled="submitting" @click="saveDraft">保存</button>
    </div>
  </div>
</template>
