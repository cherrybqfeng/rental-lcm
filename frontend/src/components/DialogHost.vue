<script setup lang="ts">
// 渲染全局表单弹层 / 确认框 / 提示条。表单按 FormSpec 生成，校验不过就地提示，不关闭。
import { computed, nextTick, reactive, ref, watch } from 'vue'
import { dialog } from '../stores/dialog'
import { validateValues, type Any, type Field } from '../lib/forms'

const values = reactive<Any>({})
const rows = ref<Any[]>([])
const error = ref('')
const busy = ref(false)
const root = ref<HTMLElement | null>(null)

const spec = computed(() => dialog.form?.spec ?? null)

watch(spec, async (s) => {
  error.value = ''
  Object.keys(values).forEach((k) => delete values[k])
  rows.value = []
  if (!s) return
  for (const f of s.fields) values[f.key] = f.type === 'multiselect' ? [...(f.values ?? [])] : f.value ?? (f.type === 'select' ? f.options?.[0]?.value ?? '' : '')
  await nextTick()
  root.value?.querySelector<HTMLElement>('input:not([type=checkbox]), select, textarea')?.focus()
})

function addRow() {
  rows.value.push(Object.fromEntries((spec.value?.rows?.columns ?? []).map((c) => [c.key, ''])))
}

function close(v: Any | null) {
  const f = dialog.form
  dialog.form = null
  f?.resolve(v)
}

async function submit() {
  if (!spec.value || busy.value) return
  const v: Any = { ...values }
  for (const k of Object.keys(v)) if (typeof v[k] === 'string') v[k] = v[k].trim()
  if (spec.value.rows) {
    v[spec.value.rows.key] = rows.value
      .map((r) => Object.fromEntries(Object.entries(r).map(([k, x]) => [k, String(x).trim()])))
      .filter((r) => Object.values(r).some(Boolean))
  }
  const m = validateValues(spec.value, v)
  if (m) { error.value = m; return }
  if (spec.value.onSubmit) {
    busy.value = true
    error.value = ''
    const err = await spec.value.onSubmit(v)
    busy.value = false
    if (err) { error.value = err; return }
  }
  close(v)
}

function onKey(e: KeyboardEvent) {
  if (e.key === 'Escape') { e.stopPropagation(); dialog.form ? close(null) : dialog.confirm && answer(false) }
  else if (e.key === 'Enter' && dialog.form && (e.target as HTMLElement).tagName === 'INPUT') { e.preventDefault(); submit() }
}

function answer(v: boolean) {
  const c = dialog.confirm
  dialog.confirm = null
  c?.resolve(v)
}

const isLong = (f: Field) => f.full || f.type === 'textarea' || f.type === 'multiselect' || f.type === 'file'

// 按 section 把字段切成若干块；未指定 section 的字段保持原有连续排布
const groups = computed(() => {
  const out: { title: string; fields: Field[] }[] = []
  for (const f of spec.value?.fields ?? []) {
    const title = f.section ?? ''
    if (!out.length || out[out.length - 1].title !== title) out.push({ title, fields: [] })
    out[out.length - 1].fields.push(f)
  }
  return out
})
</script>

<template>
  <div @keydown.capture="onKey">
    <div v-if="spec" class="modal-mask on" @mousedown.self="close(null)">
      <div ref="root" class="modal" :style="{ width: spec.wide || spec.rows ? '680px' : '480px' }" role="dialog" aria-modal="true">
        <div class="m-head" :class="{ 'no-wrap-title': spec.titleNoWrap }">
          <span class="t">{{ spec.title }}</span>
          <span v-if="spec.sub" class="sub" style="font-size:11.5px;color:#8a96ad;margin-left:10px">{{ spec.sub }}</span>
          <span class="x" title="关闭" @click="close(null)">✕</span>
        </div>
        <div class="m-body">
          <div v-for="(g, gi) in groups" :key="gi">
            <div v-if="g.title" class="f-sec">{{ g.title }}</div>
            <div class="f-grid">
              <template v-for="f in g.fields" :key="f.key">
                <div v-if="!f.hidden" :class="{ full: isLong(f) }">
                  <label>{{ f.label }}<span v-if="f.required" class="req">*</span></label>
                  <select v-if="f.type === 'select'" v-model="values[f.key]" :disabled="f.disabled">
                    <option v-for="o in f.options" :key="o.value" :value="o.value">{{ o.label }}</option>
                  </select>
                  <div v-else-if="f.type === 'multiselect'" class="ms">
                    <label v-for="o in f.options" :key="o.value" class="ms-i">
                      <input type="checkbox" :value="o.value" v-model="values[f.key]" :disabled="f.disabled" />
                      <span>{{ o.label }}</span>
                    </label>
                  </div>
                  <textarea v-else-if="f.type === 'textarea'" v-model="values[f.key]" :placeholder="f.placeholder" :disabled="f.disabled" rows="3" class="ta"></textarea>
                  <input v-else-if="f.type === 'file'" type="file" :accept="f.accept" :disabled="f.disabled" class="file-inp"
                    @change="values[f.key] = ($event.target as HTMLInputElement).files?.[0] ?? ''" />
                  <input v-else v-model="values[f.key]" :placeholder="f.placeholder || (f.type === 'date' ? 'YYYY-MM-DD' : '')" :disabled="f.disabled" :inputmode="f.type === 'number' ? 'decimal' : undefined" />
                </div>
              </template>
            </div>
          </div>
          <template v-if="spec.rows">
            <div class="f-sec" style="margin-top:16px">{{ spec.rows.title }}</div>
            <div v-for="(r, i) in rows" :key="i" class="f-grid" :style="{ gridTemplateColumns: spec.rows.columns.map((c) => (c.key === 'basis' ? '2fr' : '1fr')).join(' ') + ' 28px', marginBottom: '8px', alignItems: 'end' }">
              <div v-for="c in spec.rows.columns" :key="c.key">
                <label>{{ c.label }}</label>
                <input v-model="r[c.key]" :placeholder="c.placeholder" />
              </div>
              <span class="x" style="cursor:pointer;color:#8a96ad;padding-bottom:7px;text-align:center" title="删除此行" @click="rows.splice(i, 1)">✕</span>
            </div>
            <span class="lnk" @click="addRow">＋ 添加一行</span>
            <div v-if="spec.rows.hint" style="font-size:11.5px;color:#8a96ad;margin-top:10px">{{ spec.rows.hint }}</div>
          </template>
          <div class="form-err">{{ error }}</div>
        </div>
        <div class="m-foot">
          <button class="btn btn-o" @click="close(null)">取消</button>
          <button class="btn" :class="spec.danger ? 'btn-w' : 'btn-p'" :disabled="busy" @click="submit">{{ busy ? '处理中…' : spec.submit ?? '确定' }}</button>
        </div>
      </div>
    </div>

    <div v-if="dialog.confirm" class="modal-mask on" @mousedown.self="answer(false)">
      <div class="modal" style="width:420px" role="alertdialog" aria-modal="true">
        <div class="m-body" style="padding:22px 22px 8px;font-size:13.5px;line-height:1.8">{{ dialog.confirm.message }}</div>
        <div class="m-foot">
          <button class="btn btn-o" @click="answer(false)">取消</button>
          <button class="btn" :class="dialog.confirm.danger ? 'btn-w' : 'btn-p'" @click="answer(true)">确定</button>
        </div>
      </div>
    </div>

    <div v-if="dialog.toast" class="app-toast" role="status">{{ dialog.toast }}</div>
  </div>
</template>

<style scoped>
.m-head.no-wrap-title .t{white-space:nowrap;flex:0 0 auto}
.m-head.no-wrap-title .sub{flex:1 1 auto;min-width:0;line-height:1.45}
.form-err{color:var(--bad);font-size:12px;margin-top:12px;min-height:16px}
.ta{width:100%;border:1px solid #dbe3ee;border-radius:7px;padding:7px 10px;font:inherit;resize:vertical}
.ms{max-height:180px;overflow:auto;border:1px solid #dbe3ee;border-radius:7px;padding:6px 10px;background:#fff}
.ms-i{display:flex;align-items:center;gap:7px;font-size:12.5px;padding:4px 0;cursor:pointer;font-weight:400}
.ms-i input{width:auto;margin:0}
.app-toast{position:fixed;top:16px;left:50%;transform:translateX(-50%);background:#1d2433;color:#fff;padding:9px 18px;border-radius:8px;font-size:13px;z-index:400;max-width:80vw;box-shadow:var(--shadow)}
</style>
