// 出租矩阵：楼层名、列键、单元格状态（纯函数）
import type { Any } from './forms'

const CN = ['', '一', '二', '三', '四', '五', '六', '七', '八', '九', '十']
export function floorLabel(n: number): string {
  if (n <= 10) return `${CN[n]}层`
  if (n < 20) return `十${CN[n - 10]}层`
  return `${CN[Math.floor(n / 10)]}十${CN[n % 10]}层`.replace('十十', '十')
}

/** 房号尾号：去掉楼层前缀（1203 / 楼层 12 → "03"；0910 / 楼层 9 → "10"；子房间 2091 / 楼层 2 → "091"） */
export function colKey(u: Any): string {
  const room = String(u.room)
  for (const pre of [String(u.floor_num).padStart(2, '0'), String(u.floor_num)]) {
    if (room.startsWith(pre) && room.length > pre.length) return room.slice(pre.length)
  }
  return room
}

export function cellClass(u: Any): string {
  if (u.unit_status === '在租') return u.contract_lc === 'expired' ? 'st-exp' : 'st-lea'
  return ({ 空置: 'st-vac', 锁定: 'st-loc', 退租中: 'st-exi', 整备中: 'st-pre' } as Any)[u.unit_status] ?? 'st-vac'
}

export interface Grid { cols: string[]; floors: number[]; at: (floor: number, col: string) => Any | undefined }
export function buildGrid(units: Any[]): Grid {
  const cols = Array.from(new Set(units.map(colKey))).sort((a, b) => a.localeCompare(b, undefined, { numeric: true }))
  const floors = Array.from(new Set(units.map((u) => u.floor_num as number))).sort((a, b) => a - b)
  return { cols, floors, at: (f, c) => units.find((u) => u.floor_num === f && colKey(u) === c) }
}
