<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '../api/client'
import { run, usePage } from '../composables/usePage'
import { can } from '../stores/auth'
import { formAction, openForm } from '../stores/dialog'
import type { Any } from '../lib/forms'

const router = useRouter()
const rules = ref<Any[]>([])
const msgs = ref<Any[]>([])
const unread = ref(0)
const only = ref(false)
const { loading, denied, reload } = usePage(async () => {
  const [r, m] = await Promise.all([api('/reminders/rules'), api('/reminders?page_size=100')])
  rules.value = r; msgs.value = m.items; unread.value = m.unread
  window.dispatchEvent(new Event('reminders-changed'))
})

const shown = computed(() => msgs.value.filter((m) => !only.value || !m.read))
const canRule = computed(() => can('reminder.rule_manage', 'full'))
const cls = (c: string) => (/逾期|催/.test(c) ? 'b-bad' : /到期|退/.test(c) ? 'b-warn' : 'b-info')

async function scan() { const r = await run(() => api('/reminders/scan', { method: 'POST' })); if (r) { await openForm({ title: '扫描完成', sub: `本次新生成 ${r.created} 条提醒`, fields: [], submit: '知道了' }); await reload() } }
async function readAll() { if (await run(() => api('/reminders/read-all', { method: 'POST' }), '已全部标为已读')) await reload() }
async function readOne(m: Any) { if (!m.read) { await run(() => api(`/reminders/${m.id}/read`, { method: 'POST' })); await reload() } }
function open(m: Any) {
  void readOne(m)
  if (m.ref_type === 'contract') router.push({ name: 'contract-detail', params: { no: m.ref_id } })
  else if (m.ref_type === 'bill') router.push({ name: 'ledger' })
}
async function toggle(r: Any) {
  if (await run(() => api(`/reminders/rules/${encodeURIComponent(r.code)}`, { method: 'PUT', body: { enabled: !r.enabled } }), `${r.name}：已${r.enabled ? '关闭' : '开启'}`)) await reload()
}
async function editLead(r: Any) {
  const ok = await formAction({ title: `提前量 · ${r.name}`, sub: '多个提前量用逗号分隔，如 180,90,60,30（天）', fields: [{ key: 'lead', label: '提前量（天）', required: true, value: (r.lead_days ?? []).join(','), full: true }] },
    (v) => {
      const lead = String(v.lead).split(/[,，\s]+/).filter(Boolean).map(Number)
      if (!lead.length || lead.some((n) => !Number.isInteger(n) || n < 0)) throw new Error('提前量须为非负整数，如 180,90,60,30')
      return api(`/reminders/rules/${encodeURIComponent(r.code)}`, { method: 'PUT', body: { lead_days: lead } })
    }, '已保存')
  if (ok) await reload()
}
</script>

<template>
  <div class="main">
    <div class="pagehead">
      <div><h1>提醒中心</h1><div class="sub">关键日期自动扫描（每日 08:00）· 站内提醒 · 未读 {{ unread }} 条</div></div>
      <div class="acts"><button v-if="canRule" class="btn btn-o" @click="scan">手动扫描一次</button><button class="btn btn-o" :disabled="!unread" @click="readAll">全部标为已读</button></div>
    </div>
    <div v-if="denied" class="denied">当前角色无权查看提醒。</div>
    <div v-else class="grid2o">
      <div class="card t">
        <div style="padding:12px 16px;border-bottom:1px solid var(--line);font-size:13.5px;font-weight:700">提醒规则（{{ rules.length }} 类）</div>
        <table class="tb">
          <thead><tr><th>规则</th><th>提前量（天）</th><th>渠道</th><th style="width:60px">启用</th></tr></thead>
          <tbody>
            <tr v-for="r in rules" :key="r.code">
              <td>{{ r.name }}</td>
              <td class="mono">{{ (r.lead_days ?? []).join(' / ') }} <span v-if="canRule" class="lnk" style="margin-left:6px" @click="editLead(r)">改</span></td>
              <td>{{ Array.isArray(r.channels) ? r.channels.join(' + ') : r.channels }}</td>
              <td><span class="badge" :class="r.enabled ? 'b-ok' : 'b-gray'" :style="canRule ? 'cursor:pointer' : ''" :title="canRule ? '点击切换' : ''" @click="canRule && toggle(r)">{{ r.enabled ? '开' : '关' }}</span></td>
            </tr>
            <tr v-if="!rules.length"><td colspan="4" class="empty">{{ loading ? '载入中…' : '暂无规则' }}</td></tr>
          </tbody>
        </table>
        <div style="padding:10px 16px;border-top:1px solid var(--line);font-size:11.5px;color:#8a96ad">规则变更即时生效并写入审计；仅有权限的角色可改。目前扫描覆盖：合同到期、租金应付、逾期催收。</div>
      </div>
      <div class="card t">
        <div style="padding:12px 16px;border-bottom:1px solid var(--line);display:flex;align-items:center">
          <span style="font-size:13.5px;font-weight:700">消息</span><span class="badge b-bad" style="margin-left:8px">未读 {{ unread }}</span>
          <label style="margin-left:auto;font-size:12px;color:#5b6673;display:flex;gap:5px;align-items:center"><input v-model="only" type="checkbox" /> 只看未读</label>
        </div>
        <div style="padding:12px 14px;display:flex;flex-direction:column;gap:10px">
          <div v-for="m in shown" :key="m.id" class="mp-card" :style="m.read ? 'opacity:.6' : ''">
            <div style="display:flex;gap:8px;align-items:center"><span class="badge" :class="cls(m.category)">{{ m.category }}</span><span style="margin-left:auto;font-size:11px;color:#8a96ad">{{ m.fire_date }}</span></div>
            <div style="font-size:12.5px;margin-top:6px">{{ m.title }}</div>
            <div style="margin-top:6px;display:flex;gap:12px;font-size:12px">
              <span v-if="['contract', 'bill'].includes(m.ref_type)" class="lnk" @click="open(m)">{{ m.ref_type === 'contract' ? '查看合同 →' : '查看台账 →' }}</span>
              <span v-if="!m.read" class="lnk" @click="readOne(m)">标为已读</span>
            </div>
          </div>
          <div v-if="!shown.length" class="empty">没有消息</div>
        </div>
      </div>
    </div>
  </div>
</template>
