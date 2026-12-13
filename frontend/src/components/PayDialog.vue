<script setup lang="ts">
// 登记收款：选择待核销账单 → 录入收款信息 → 按到期日先后分配 → 逐张调用核销接口（每张带幂等键）
import { computed, reactive, ref, watch } from 'vue'
import { api } from '../api/client'
import { errMsg } from '../composables/usePage'
import { toast } from '../stores/dialog'
import { allocate, parseAmount, validateWriteOff, type PayBill } from '../lib/payments'
import { fmtMoney, todayLocal } from '../lib/format'
import { isDate } from '../lib/forms'

const props = defineProps<{ bills: PayBill[]; preselect?: string; mode?: 'full' | 'partial' }>()
const emit = defineEmits<{ (e: 'close'): void; (e: 'saved'): void }>()

const search = ref('')
const selected = reactive(new Set<string>(props.preselect ? [props.preselect] : []))
const pending = computed(() => props.bills.filter((b) => b.outstanding > 0))
const list = computed(() => pending.value.filter((b) => !search.value.trim() || `${b.contract_id} ${b.tenant}`.toLowerCase().includes(search.value.trim().toLowerCase())))
const picked = computed(() => pending.value.filter((b) => selected.has(b.bill_no)))
const cap = computed(() => Math.round(picked.value.reduce((a, b) => a + b.outstanding, 0) * 100) / 100)
const mode = ref<'full' | 'partial'>(props.mode ?? 'partial')

const f = reactive({ date: todayLocal(), amount: '', method: '银行转账', voucher: '', check: '', remark: '' })
if (props.preselect && mode.value === 'full') f.amount = cap.value.toFixed(2)

const amount = computed(() => parseAmount(f.amount))
const plan = computed(() => allocate(amount.value, picked.value))
const busy = ref(false)
const keys: Record<string, string> = {}
watch([mode, () => amount.value, () => [...selected].join(',')], () => {
  if (mode.value === 'full') f.amount = cap.value.toFixed(2)
  Object.keys(keys).forEach((k) => delete keys[k])
})

function setMode(m: 'full' | 'partial') {
  mode.value = m
  f.amount = m === 'full' ? cap.value.toFixed(2) : ''
}
function toggle(no: string) { selected.has(no) ? selected.delete(no) : selected.add(no) }

async function save(more: boolean) {
  const err = validateWriteOff(amount.value, picked.value, mode.value)
  if (err) return toast(err)
  if (!isDate(f.date)) return toast('收款日期格式须为 YYYY-MM-DD')
  if (f.method === '支票' && !f.check.trim()) return toast('支票方式须填写票据号码')
  const note = [`方式：${f.method}`, f.check && `票据：${f.check}`, f.remark].filter(Boolean).join('；')
  const todo = plan.value.filter((a) => a.amount > 0)
  let done = 0
  busy.value = true
  try {
    for (const a of todo) {
      keys[a.bill.bill_no] ||= crypto.randomUUID?.() ?? `${Date.now()}-${a.bill.bill_no}`
      await api(`/receivables/${encodeURIComponent(a.bill.bill_no)}/write-off`, {
        method: 'POST', headers: { 'Idempotency-Key': keys[a.bill.bill_no] },
        body: { amount: a.amount, paid_date: f.date, voucher_no: f.voucher.trim(), remark: note },
      })
      done++
    }
  } catch (e) {
    emit('saved')
    toast(done ? `已核销 ${done}/${todo.length} 张后失败：${errMsg(e)}（可检查后重试，已成功的不会重复）` : errMsg(e))
    busy.value = false
    return
  }
  busy.value = false
  emit('saved')
  toast(`✓ 已${mode.value === 'full' ? '全额' : '部分'}核销 ${fmtMoney(amount.value)}，涉及 ${todo.length} 张账单`)
  if (more) { f.amount = ''; f.voucher = ''; f.remark = ''; selected.clear() } else emit('close')
}
</script>

<template>
  <div class="modal-mask on" @mousedown.self="emit('close')" @keydown.esc="emit('close')">
    <div class="modal modal-wide" role="dialog" aria-modal="true">
      <div class="m-head">
        <span class="t">登记收款</span>
        <span style="font-size:11.5px;color:#8a96ad;margin-left:10px">登记到账金额（不含税）并核销对应应收账单 · 一笔记账可拆多笔核销</span>
        <span class="x" @click="emit('close')">✕</span>
      </div>
      <div class="m-body">
        <div class="pay-grid">
          <div>
            <div class="f-sec"><span class="no">1</span>选择合同与待核销账单</div>
            <input v-model="search" class="inp" style="width:100%;margin-bottom:8px" placeholder="搜索合同号 / 承租人…" />
            <div class="billbox">
              <div v-for="b in list" :key="b.bill_no" class="bill" :class="{ sel: selected.has(b.bill_no) }">
                <label>
                  <input type="checkbox" :checked="selected.has(b.bill_no)" @change="toggle(b.bill_no)" />
                  <span class="mono">{{ b.contract_id }}</span> {{ b.tenant }} · {{ b.cat }} {{ b.period_from ?? b.due_date }}
                </label>
                <div class="bm">应收 {{ fmtMoney(b.amount) }} · 未收 {{ fmtMoney(b.outstanding) }} ·
                  <span v-if="b.bill_status === 'overdue'" style="color:var(--bad)">逾期 {{ b.overdue_days }} 天</span>
                  <template v-else>{{ b.bill_status === 'partial' ? '部分核销' : '待核销' }}</template>
                </div>
              </div>
              <div v-if="!list.length" class="empty">没有待核销的账单</div>
            </div>
          </div>
          <div>
            <div class="f-sec"><span class="no">2</span>核销方式与收款信息</div>
            <div style="margin-bottom:10px">
              <button type="button" class="btn btn-s" :class="mode === 'full' ? 'btn-p' : 'btn-o'" @click="setMode('full')">全额核销</button>
              <button type="button" class="btn btn-s" :class="mode === 'partial' ? 'btn-p' : 'btn-o'" style="margin-left:6px" @click="setMode('partial')">部分核销</button>
              <span style="font-size:11.5px;color:#8a96ad;margin-left:8px">{{ mode === 'full' ? '金额自动取所选账单未收合计，不可修改' : '金额须大于 0 且小于所选账单未收合计' }}</span>
            </div>
            <div class="f-grid" style="grid-template-columns:1fr 1fr">
              <div><label>收款日期<span class="req">*</span></label><input v-model="f.date" /></div>
              <div><label>收款金额（元，不含税）<span class="req">*</span></label><input v-model="f.amount" inputmode="decimal" :disabled="mode === 'full'" /></div>
              <div><label>收款方式<span class="req">*</span></label>
                <select v-model="f.method"><option>银行转账</option><option>支票</option><option>微信支付</option><option>支付宝</option><option>现金</option><option>银行代扣</option></select></div>
              <div><label>银行流水号 / 凭证号</label><input v-model="f.voucher" placeholder="如 2026102300xxxx" /></div>
              <div><label>票据号码（支票）</label><input v-model="f.check" placeholder="支票方式必填" /></div>
              <div><label>备注</label><input v-model="f.remark" placeholder="如部分付款协商" /></div>
            </div>
            <div class="f-sec"><span class="no">3</span>核销分配预览</div>
            <table class="tb">
              <thead><tr><th>账单</th><th class="num">未收（不含税）</th><th class="num">本次核销（不含税）</th><th>核销后</th></tr></thead>
              <tbody>
                <tr v-for="a in plan" :key="a.bill.bill_no">
                  <td class="mono">{{ a.bill.contract_id }} {{ a.bill.cat }} {{ a.bill.period_from ?? a.bill.due_date }}</td>
                  <td class="num">{{ fmtMoney(a.bill.outstanding) }}</td>
                  <td class="num" style="color:var(--ok)">{{ fmtMoney(a.amount) }}</td>
                  <td><span class="badge" :class="a.amount >= a.bill.outstanding - 0.004 ? 'b-ok' : a.amount > 0 ? 'b-warn' : 'b-gray'">{{ a.amount >= a.bill.outstanding - 0.004 ? '全额核销' : a.amount > 0 ? '部分核销' : '待核销' }}</span></td>
                </tr>
                <tr v-if="!plan.length"><td colspan="4" class="empty">未选择账单</td></tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>
      <div class="m-foot">
        <button class="btn btn-o" @click="emit('close')">取消</button>
        <button class="btn btn-o" :disabled="busy" @click="save(true)">保存并继续登记</button>
        <button class="btn btn-p" :disabled="busy" @click="save(false)">保存</button>
        <span class="sp">保存后台账口径同步刷新；核销写入 receipt 与 audit_log</span>
      </div>
    </div>
  </div>
</template>
