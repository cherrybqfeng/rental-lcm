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
// 总面积 / 在租面积均取房源的计租面积（rent_area）
const totalArea = computed(() => units.value.reduce((a, u) => a + Number(u.rent_area ?? 0), 0))
const area = computed(() => rented.value.reduce((a, u) => a + Number(u.rent_area ?? 0), 0))
const areaText = (n: number) => Math.round(n).toLocaleString('en-US')
const roomRate = computed(() => (units.value.length ? (rented.value.length / units.value.length) * 100 : 0).toFixed(1))
const areaRate = computed(() => (totalArea.value ? (area.value / totalArea.value) * 100 : 0).toFixed(1))
const canEdit = computed(() => can('unit.manage', 'full'))
const canAdd = computed(() => can('unit.add', 'full'))
const canDelete = computed(() => can('unit.delete', 'full'))
const canMerge = computed(() => can('unit.merge', 'full'))
const LEGEND: [string, string][] = [['空置', 'b-gray'], ['在租', 'b-ok'], ['已到期', ''], ['锁定', 'b-info'], ['退租中', 'b-warn'], ['整备中', '']]

async function addUnit() {
  const ok = await formAction({ title: '添加房源', sub: '新增可出租房间', submit: '添加', wide: true, fields: [
    { key: 'unit_id', label: '房源编号', required: true, placeholder: '如：3-A-2-201' },
    { key: 'block', label: '楼栋', required: true, placeholder: '如：A' },
    { key: 'floor_num', label: '楼层', type: 'number', required: true, placeholder: '如：2' },
    { key: 'room', label: '房号', required: true, placeholder: '如：201' },
    { key: 'rent_area', label: '招租面积(㎡)', type: 'number', required: true, placeholder: '如：120.5' },
    { key: 'unit_status', label: '初始状态', type: 'select', value: '空置', options: [{ value: '空置', label: '空置' }, { value: '锁定', label: '锁定' }, { value: '整备中', label: '整备中' }] }] },
    (v) => api('/units', { method: 'POST', body: { ...v, floor_num: Number(v.floor_num), rent_area: Number(v.rent_area) } }))
  if (ok) await reload()
}

async function editUnit(u: Any) {
  const ok = await formAction({ title: `编辑房源 ${u.unit_id}`, submit: '保存', wide: true, fields: [
    { key: 'unit_id', label: '房源编号', value: u.unit_id, disabled: true },
    { key: 'block', label: '楼栋', required: true, value: u.block },
    { key: 'floor_num', label: '楼层', type: 'number', required: true, value: String(u.floor_num) },
    { key: 'room', label: '房号', required: true, value: u.room },
    { key: 'rent_area', label: '招租面积(㎡)', type: 'number', required: true, value: String(u.rent_area) },
    { key: 'unit_status', label: '状态', type: 'select', value: u.unit_status, options: [{ value: '空置', label: '空置' }, { value: '锁定', label: '锁定' }, { value: '整备中', label: '整备中' }] }] },
    (v) => api(`/units/${encodeURIComponent(u.unit_id)}`, { method: 'PUT', body: { ...v, floor_num: Number(v.floor_num), rent_area: Number(v.rent_area) } }))
  if (ok) { picked.value = null; await reload() }
}

async function deleteUnit(u: Any) {
  if (u.unit_status === '在租' || u.unit_status === '退租中') {
    await confirmBox('在租或退租中的房源不能删除', false)
    return
  }
  if (!(await confirmBox(`确认删除房源 ${u.unit_id}？此操作不可撤销。`, true))) return
  if (await run(() => api(`/units/${encodeURIComponent(u.unit_id)}`, { method: 'DELETE' }), '已删除')) { picked.value = null; await reload() }
}

async function mergeUnits() {
  // 需要选择多个空置房源进行合并
  const candidates = units.value.filter((u) => u.unit_status === '空置' && !u.split_of)
  if (candidates.length < 2) {
    await confirmBox('需要至少 2 间空置房源才能合并', false)
    return
  }
  const ok = await formAction({ title: '合并房源', sub: '选择要合并的空置房源（合并后会创建新房源，原房源标记为已合并）', submit: '合并', wide: true, fields: [
    { key: 'new_unit_id', label: '新房号', required: true, placeholder: '如：3-A-2-201-203' },
    { key: 'new_rent_area', label: '合并后面积(㎡)', type: 'number', required: true, placeholder: '自动计算或手动输入' },
    { key: 'source_units', label: '选择房源', type: 'multiselect', required: true, options: candidates.map((u) => ({ value: u.unit_id, label: `${u.unit_id} (${u.rent_area}㎡)` })) }] },
    (v) => {
      const sourceIds = Array.isArray(v.source_units) ? v.source_units : [v.source_units]
      if (sourceIds.length < 2) throw new Error('请至少选择 2 间房源')
      return api('/units/merge', { method: 'POST', body: { new_unit_id: v.new_unit_id, new_rent_area: Number(v.new_rent_area), source_units: sourceIds } })
    })
  if (ok) { picked.value = null; await reload() }
}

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
</script>

<template>
  <div class="main">
    <div class="pagehead">
      <div><h1>出租矩阵 · 3 号楼</h1>
        <div class="sub">{{ units.length }} 间（已租 {{ rented.length }} 间）· {{ areaText(totalArea) }}㎡（在租面积 {{ areaText(area) }} ㎡）· 间数出租率 {{ roomRate }}% · 面积出租率 {{ areaRate }}%</div></div>
      <div class="acts">
        <button v-if="canAdd" class="btn btn-p" @click="addUnit">＋ 添加房源</button>
        <span v-for="b in blocks" :key="b" class="chip" :class="{ on: b === block }" style="cursor:pointer" @click="block = b">{{ b }} 幢 · {{ units.filter((u) => u.block === b).length }} 间</span>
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
                  <span class="dt">月租金（不含税）</span><span class="dv mono">{{ fmtMoney(picked.monthly_rent) }}</span><span></span>
                </div></template>
              <template v-else><h3>当前无合同</h3><div style="font-size:12.5px;color:#5b6673;line-height:2">当前无在租合同，可安排招商带看。</div></template>
            </div>
          </div>
        </div>
        <div class="m-foot">
          <button class="btn btn-o" @click="picked = null">关闭</button>
          <template v-if="canEdit">
            <button v-if="picked.unit_status === '空置'" class="btn btn-o" @click="editUnit(picked)">编辑</button>
            <button v-if="canDelete && picked.unit_status !== '在租' && picked.unit_status !== '退租中'" class="btn btn-w" @click="deleteUnit(picked)">删除</button>
            <button v-if="picked.unit_status === '空置'" class="btn btn-o" @click="setStatus(picked, '锁定')">锁定</button>
            <button v-if="picked.unit_status === '空置'" class="btn btn-o" @click="setStatus(picked, '整备中')">整备中</button>
            <button v-if="picked.unit_status === '空置'" class="btn btn-o" @click="split(picked)">拆分</button>
            <button v-if="canMerge && picked.unit_status === '空置'" class="btn btn-o" @click="mergeUnits">合并</button>
          </template>
          <span class="sp">在租 / 退租中由合同与退租流程驱动，不可手改</span>
        </div>
      </div>
    </div>
  </div>
</template>
