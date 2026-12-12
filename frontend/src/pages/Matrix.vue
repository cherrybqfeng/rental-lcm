<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '../api/client'
import { run, usePage } from '../composables/usePage'
import { can } from '../stores/auth'
import { confirmBox, formAction } from '../stores/dialog'
import { buildGrid, cellClass, floorLabel } from '../lib/matrix'
import { fmtArea, fmtMoney } from '../lib/format'
import type { Any } from '../lib/forms'

const router = useRouter()
const units = ref<Any[]>([])
const block = ref('A')
const picked = ref<Any | null>(null)
const { loading, denied, reload } = usePage(async () => { units.value = await api('/units') })

const blocks = computed(() => Array.from(new Set(units.value.map((u) => u.block as string))).sort())
const current = computed(() => units.value.filter((u) => u.block === (blocks.value.includes(block.value) ? block.value : blocks.value[0])))
const grid = computed(() => buildGrid(current.value))
const rented = computed(() => units.value.filter((u) => ['在租', '退租中'].includes(u.unit_status)))
const area = computed(() => rented.value.reduce((a, u) => a + u.rent_area, 0))
const canView = computed(() => can('unit.view', 'read'))
const canEdit = computed(() => can('unit.status_change', 'full') || can('unit.split', 'full'))
const canStatusChange = computed(() => can('unit.status_change', 'full'))
const canSplit = computed(() => can('unit.split', 'full'))
const canCreate = computed(() => can('unit.create', 'full'))
const canDelete = computed(() => can('unit.delete', 'full'))
const LEGEND: [string, string][] = [['空置', 'b-gray'], ['在租', 'b-ok'], ['已到期', ''], ['锁定', 'b-info'], ['退租中', 'b-warn'], ['整备中', '']]

async function setStatus(u: Any, to: string) {
  if (!(await confirmBox(`将 ${u.unit_id} 设为「${to}」？`))) return
  if (await run(() => api(`/units/${encodeURIComponent(u.unit_id)}/status`, { method: 'PATCH', body: { unit_status: to } }), `${u.unit_id} 已设为${to}`)) { picked.value = null; await reload() }
}
async function split(u: Any) {
  const ok = await formAction({ title: `拆分房源 ${u.unit_id}`, sub: `父房间面积 ${fmtArea(u.rent_area)} ㎡；子房间面积合计须等于父房间`, submit: '拆分', wide: true, fields: [],
    rows: { key: 'parts', title: '子房间（至少 2 间）', requiredWhenUsed: ['room', 'rent_area'], columns: [{ key: 'room', label: '子房号', placeholder: '如 2091' }, { key: 'rent_area', label: '面积 ㎡', type: 'number', min: 0 }] } },
    (v) => {
      const parts = (v.parts as Any[]).map((p) => ({ room: p.room, rent_area: Number(p.rent_area) }))
      if (parts.length < 2) throw new Error('至少拆为 2 间')
      return api(`/units/${encodeURIComponent(u.unit_id)}/split`, { method: 'POST', body: { parts } })
    }, '已拆分')
  if (ok) { picked.value = null; await reload() }
}
async function addUnit() {
  const ok = await formAction({ title: '新建房源', sub: '填写房源基本信息后提交', submit: '新建', wide: true, fields: [
    { key: 'unit_id', label: '房号', placeholder: '如 3|A|1204', required: true },
    { key: 'building_id', label: '楼栋编号', placeholder: '如 B-03', required: true },
    { key: 'block', label: '幢号', placeholder: '如 A', required: true },
    { key: 'room', label: '房号尾号', placeholder: '如 1204', required: true },
    { key: 'floor_num', label: '楼层', type: 'number', required: true },
    { key: 'rent_area', label: '招租面积 ㎡', type: 'number', required: true },
    { key: 'actual_area', label: '建筑面积 ㎡', type: 'number' },
    { key: 'list_price', label: '挂牌单价 元/㎡/天', type: 'number' },
    { key: 'unit_status', label: '状态', required: true, options: ['空置', '锁定', '整备中'] },
  ] }, (v) => api('/units', { method: 'POST', body: v }), '已新建')
  if (ok) { picked.value = null; await reload() }
}
async function deleteUnit(u: Any) {
  if (!(await confirmBox(`确认删除房源 ${u.unit_id}？删除后仅标记墓碑，历史合同仍保留。`))) return
  const url = new URL('/units', window.location.origin)
  url.searchParams.set('unit_id', u.unit_id)
  if (await run(() => api(url.pathname + url.search, { method: 'DELETE' }), `${u.unit_id} 已删除`)) { picked.value = null; await reload() }
}
</script>

<template>
  <div class="main">
    <div class="pagehead">
      <div><h1>出租矩阵 · 3 号楼</h1>
        <div class="sub">{{ units.length }} 间 · 已租 {{ rented.length }} 间（在租面积 {{ Math.round(area).toLocaleString('en-US') }} ㎡）· 间数出租率 {{ units.length ? ((rented.length / units.length) * 100).toFixed(1) : '0.0' }}%</div></div>
      <div class="acts">
        <span v-for="b in blocks" :key="b" class="chip" :class="{ on: b === block }" style="cursor:pointer" @click="block = b">{{ b }} 幢 · {{ units.filter((u) => u.block === b).length }} 间</span>
        <button v-if="canCreate" class="btn btn-p" @click="addUnit()">+ 新建房源</button>
      </div>
    </div>
    <div v-if="denied" class="denied">当前角色无权查看房源。</div>
    <template v-else>
      <div class="filters">
        <span v-for="[n, c] in LEGEND" :key="n" class="badge" :class="c" :style="n === '已到期' ? 'background:#fdeee0;color:#b25b1e' : n === '整备中' ? 'background:#fff3bf;color:#9c6410' : ''">{{ n }}</span>
        <span style="margin-left:auto;font-size:12px;color:#8a96ad">列 = 房号尾号、行 = 楼层；点击房号查看详情</span>
      </div>
      <div class="card">
        <div class="mx-wrap">
          <div v-if="grid.floors.length" class="mx">
            <div class="mxh" :style="{ gridTemplateColumns: `52px repeat(${grid.cols.length},minmax(56px,1fr))` }">
              <span class="hd">楼层＼房号</span><span v-for="c in grid.cols" :key="c" class="hd">{{ c }}</span>
            </div>
            <div v-for="f in grid.floors" :key="f" class="mxr" :style="{ gridTemplateColumns: `52px repeat(${grid.cols.length},minmax(56px,1fr))` }">
              <span class="fl">{{ floorLabel(f) }}</span>
              <template v-for="c in grid.cols" :key="c">
                <span v-if="grid.at(f, c)" class="cell" :class="cellClass(grid.at(f, c)!)" title="点击查看房源详情" @click="picked = grid.at(f, c)!">
                  <span class="r">{{ grid.at(f, c)!.room }}</span><br /><span class="t">{{ (grid.at(f, c)!.unit_status === '空置' ? '空置' : grid.at(f, c)!.tenant ?? grid.at(f, c)!.unit_status).slice(0, 6) }}</span>
                </span>
                <span v-else></span>
              </template>
            </div>
          </div>
          <div v-else class="empty">{{ loading ? '载入中…' : '暂无房源' }}</div>
        </div>
      </div>
    </template>

    <div v-if="picked" class="modal-mask on" @mousedown.self="picked = null">
      <div class="modal" style="width:620px" role="dialog" aria-modal="true">
        <div class="m-head"><span class="t">房源详情 · {{ picked.unit_id }}</span><span class="badge b-info" style="margin-left:8px">{{ picked.unit_status }}</span><span class="x" @click="picked = null">✕</span></div>
        <div class="m-body">
          <div class="grid2o">
            <div class="card"><h3>基本信息</h3>
              <div class="dl">
                <span class="dt">房号</span><span class="dv mono">{{ picked.unit_id }}</span><span></span>
                <span class="dt">楼层</span><span class="dv mono">{{ floorLabel(picked.floor_num) }}</span><span></span>
                <span class="dt">招租面积</span><span class="dv mono">{{ fmtArea(picked.rent_area) }} ㎡</span><span></span>
                <span class="dt">拆分血缘</span><span class="dv mono">{{ picked.split_of || '—' }}</span><span></span>
              </div></div>
            <div class="card">
              <template v-if="picked.contract_no"><h3>当前合同</h3>
                <div class="dl">
                  <span class="dt">承租人</span><span class="dv">{{ picked.tenant }}</span><span></span>
                  <span class="dt">合同号</span><span class="dv mono"><a class="link" @click="router.push({ name: 'contract-detail', params: { no: picked.contract_no } })">{{ picked.contract_no }}</a></span><span></span>
                  <span class="dt">租期</span><span class="dv mono">{{ picked.rent_start }} ~ {{ picked.end_date }}</span><span></span>
                  <span class="dt">月租金</span><span class="dv mono">{{ fmtMoney(picked.monthly_rent) }}</span><span></span>
                </div></template>
              <template v-else><h3>当前无合同</h3><div style="font-size:12.5px;color:#5b6673;line-height:2">当前无在租合同，可安排招商带看。</div></template>
            </div>
          </div>
        </div>
        <div class="m-foot">
          <div style="display:flex;gap:8px;align-items:center">
            <button class="btn btn-o" @click="picked = null">关闭</button>
            <button v-if="canDelete && picked" class="btn btn-d" @click="deleteUnit(picked)">删除</button>
          </div>
          <template v-if="canStatusChange && ['空置', '锁定', '整备中'].includes(picked.unit_status)">
            <button v-if="picked.unit_status !== '空置'" class="btn btn-o" @click="setStatus(picked, '空置')">设为空置</button>
            <button v-if="picked.unit_status !== '锁定'" class="btn btn-o" @click="setStatus(picked, '锁定')">锁定</button>
            <button v-if="picked.unit_status !== '整备中'" class="btn btn-o" @click="setStatus(picked, '整备中')">整备中</button>
          </template>
          <button v-if="canSplit && picked.unit_status === '空置'" class="btn btn-o" @click="split(picked)">拆分</button>
          <span class="sp">在租 / 退租中由合同与退租流程驱动，不可手改</span>
        </div>
      </div>
    </div>
  </div>
</template>
