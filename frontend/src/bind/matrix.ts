// 出租矩阵：用 /units 重建 A / B 幢矩阵（列 = 房号尾号、行 = 楼层），单元格标记同原型；点格弹房源详情。
import { fmtArea, fmtMoney } from './contracts'

type Any = Record<string, any>

const CN = ['', '一', '二', '三', '四', '五', '六', '七', '八', '九', '十']
export function floorLabel(n: number): string {
  if (n <= 10) return `${CN[n]}层`
  if (n < 20) return `十${CN[n - 10]}层`
  return `${CN[Math.floor(n / 10)]}十${CN[n % 10]}层`.replace('十十', '十')
}

/** 单元格状态类：合同已到期的在租房显示「已到期」色 */
export function cellClass(u: Any): string {
  if (u.unit_status === '在租') return u.contract_lc === 'expired' ? 'st-exp' : 'st-lea'
  return ({ 空置: 'st-vac', 锁定: 'st-loc', 退租中: 'st-exi', 整备中: 'st-pre' } as Any)[u.unit_status] ?? 'st-vac'
}
const STATUS_BADGE: Record<string, string> = { 空置: 'b-gray', 在租: 'b-ok', 锁定: 'b-info', 退租中: 'b-warn', 整备中: 'b-warn' }

const el = <K extends keyof HTMLElementTagNameMap>(tag: K, cls?: string, text?: string, style?: string) => {
  const e = document.createElement(tag)
  if (cls) e.className = cls
  if (text !== undefined) e.textContent = text
  if (style) e.setAttribute('style', style)
  return e
}

/** 房号尾号：去掉楼层前缀（1203 / 楼层 12 → "03"；0910 / 楼层 9 → "10"；子房间 2091 / 楼层 2 → "091"） */
export const colKey = (u: Any) => {
  const room = String(u.room)
  for (const pre of [String(u.floor_num).padStart(2, '0'), String(u.floor_num)]) if (room.startsWith(pre) && room.length > pre.length) return room.slice(pre.length)
  return room
}

export function cell(u: Any, onOpen: (u: Any) => void): HTMLElement {
  const c = el('span', `cell ${cellClass(u)}`)
  c.title = '点击查看房源详情'
  const t = u.unit_status === '空置' ? '空置' : (u.tenant ?? u.unit_status)
  c.append(el('span', 'r', u.room), document.createElement('br'), el('span', 't', String(t).slice(0, 6)))
  c.addEventListener('click', () => onOpen(u))
  return c
}

export function blockGrid(units: Any[], onOpen: (u: Any) => void): { grid: HTMLElement; rented: number; vacant: number } {
  const cols = Array.from(new Set(units.map(colKey))).sort((a, b) => a.localeCompare(b, undefined, { numeric: true }))
  const floors = Array.from(new Set(units.map((u) => u.floor_num))).sort((a, b) => a - b)
  const tpl = `52px repeat(${Math.max(cols.length, 1)},minmax(56px,1fr))`
  const root = el('div', 'mx')
  const head = el('div', 'mxh', undefined, `grid-template-columns:${tpl}`)
  head.append(el('span', 'hd', '楼层＼房号'), ...cols.map((c) => el('span', 'hd', c)))
  root.append(head)
  for (const f of floors) {
    const row = el('div', 'mxr', undefined, `grid-template-columns:${tpl}`)
    row.append(el('span', 'fl', floorLabel(f)))
    for (const c of cols) {
      const u = units.find((x) => x.floor_num === f && colKey(x) === c)
      row.append(u ? cell(u, onOpen) : el('span'))
    }
    root.append(row)
  }
  const rented = units.filter((u) => u.unit_status !== '空置').length
  const wrap = el('div', 'mx-wrap')
  wrap.append(root)
  return { grid: wrap, rented, vacant: units.length - rented }
}

export function renderMatrix(root: ParentNode, all: Any[], onOpen: (u: Any) => void) {
  const sc = root.querySelector('#sc-matrix')
  if (!sc) return
  const units = all.filter((u) => !u.is_deleted)
  const total = units.length
  const rented = units.filter((u) => ['在租', '退租中'].includes(u.unit_status))
  const area = rented.reduce((a, u) => a + (u.rent_area ?? 0), 0)
  const blocks: Record<string, Any[]> = { A: [], B: [] }
  for (const u of units) (blocks[u.block] ??= []).push(u)
  const h1 = sc.querySelector('.pagehead h1')
  if (h1) h1.textContent = `出租矩阵 · 3 号楼（A 幢 ${blocks.A.length} 间 / B 幢 ${blocks.B.length} 间）`
  const sub = sc.querySelector('.pagehead .sub')
  if (sub) sub.textContent = `真实房源数据（${total} 间）· 列 = 房号、行 = 楼层 · 承租人 ≤6 字`
  const chipA = sc.querySelector('#mxChipA'); const chipB = sc.querySelector('#mxChipB')
  if (chipA) chipA.textContent = `A 幢 · ${blocks.A.length} 间`
  if (chipB) chipB.textContent = `B 幢 · ${blocks.B.length} 间`
  const sum = sc.querySelector('.filters')?.lastElementChild
  if (sum) sum.textContent = `合计：已租 ${rented.length} / ${total} 间 ｜ 在租面积 ${Math.round(area).toLocaleString('en-US')} ㎡ ｜ 间数出租率 ${total ? ((rented.length / total) * 100).toFixed(1) : '0.0'}%`
  for (const [k, id] of [['A', 'mx-a'], ['B', 'mx-b']] as const) {
    const card = sc.querySelector(`#${id}`)
    if (!card) continue
    const { grid, vacant } = blockGrid(blocks[k], onOpen)
    const rentedN = blocks[k].length - vacant
    const meta = card.querySelector('div > span:last-child')
    if (meta) meta.textContent = `已租 ${rentedN} / ${blocks[k].length} 间 ｜ 空置 ${vacant} 间`
    card.querySelector('.mx-wrap')?.replaceWith(grid)
  }
  sc.querySelectorAll('.hint').forEach((h) => { if (h.textContent?.startsWith('数据口径')) h.textContent = '数据口径：房源与合同均取自系统实时数据；已租 = 房源状态为在租 / 退租中；子房间按各自房号独立成格。' })
}

export function renderUnitModal(root: ParentNode, u: Any) {
  const title = root.querySelector('#unitTitle'); const st = root.querySelector('#unitStatus'); const body = root.querySelector('#unitBody')
  if (!title || !st || !body) return
  title.textContent = `房源详情 · ${u.unit_id}`
  st.replaceChildren(el('span', `badge ${STATUS_BADGE[u.unit_status] ?? 'b-gray'}`, u.unit_status))
  const dl = (rows: [string, string][]) => {
    const d = el('div', 'dl')
    for (const [k, v] of rows) d.append(el('span', 'dt', k), el('span', 'dv mono', v), el('span'))
    return d
  }
  const base = el('div', 'card'); base.append(el('h3', undefined, '基本信息'), dl([
    ['房号', u.unit_id], ['楼号 / 幢 / 楼层', `3 号楼 / ${u.block} / ${floorLabel(u.floor_num)}`], ['招租面积', `${fmtArea(u.rent_area)} ㎡`],
    ['拆分血缘', u.split_of || '—']]))
  const cur = el('div', 'card')
  if (u.contract_no) {
    cur.append(el('h3', undefined, '当前合同'), dl([['承租人', u.tenant ?? '—'], ['合同号', u.contract_no],
      ['租期', `${u.rent_start ?? '—'} ~ ${u.end_date ?? '—'}`], ['月租金', u.monthly_rent != null ? fmtMoney(u.monthly_rent) : '—']]))
  } else {
    cur.append(el('h3', undefined, '当前无合同'), el('div', undefined, '当前无在租合同，可安排招商带看。', 'font-size:12.5px;color:#5b6673;line-height:2'))
  }
  const grid = el('div', 'grid2o'); grid.append(base, cur)
  body.replaceChildren(grid)
  root.querySelector('#unitModal')?.classList.add('on')
}
