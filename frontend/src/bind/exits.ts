// 退租：概览文案与场景 chips 用真实退租单替换；点 chip 切到同类型场景面板。
// 各场景下 8 步面板的明细仍是原型示例（尚未接入），提示语里明确标注。
type Any = Record<string, any>

export const REASON: Record<string, string> = { early: '提前退租', expiry: '到期退租', breach: '违约清退' }
const STEPS = ['受理立案', '费用测算', '协商签署', '现场验收', '费用结清', '押金处理', '房屋交还', '归档释放']

export function exitTip(e: Any): string {
  if (e.status === 'done') return `${e.no}：已办结归档（步骤明细仍为原型示例）`
  if (e.status === 'cancel') return `${e.no}：已撤销`
  const n = Math.min(Math.max(e.step ?? 1, 1), 8)
  return `${e.no}：正在办理 ${REASON[e.reason] ?? e.reason} · 第 ${n} / 8 步「${STEPS[n - 1]}」（步骤明细仍为原型示例）`
}

export function renderExits(root: ParentNode, items: Any[], goScene: (scene: string) => void, onSelect: (e: Any | null) => void = () => {}) {
  const sc = root.querySelector('#sc-exit')
  if (!sc) return
  const active = items.filter((e) => e.status === 'active')
  const cnt = (r: string) => active.filter((e) => e.reason === r).length
  const sub = sc.querySelector('.pagehead .sub')
  if (sub) sub.textContent = `进行中 ${active.length} 张（提前退租 ${cnt('early')} · 到期退租 ${cnt('expiry')} · 违约清退 ${cnt('breach')}）｜ 累计退租单 ${items.length} 张`
  const bar = sc.querySelector('#exitChips')
  if (!bar) return
  const tip = bar.querySelector<HTMLElement>('#exitTip')
  const chips = active.map((e) => {
    const c = document.createElement('span')
    c.className = 'chip'
    c.dataset.scene = REASON[e.reason]
    c.dataset.exit = e.no
    c.textContent = `${REASON[e.reason] ?? e.reason}　${e.no}`
    c.addEventListener('click', () => {
      bar.querySelectorAll('.chip').forEach((x) => x.classList.toggle('on', x === c))
      goScene(REASON[e.reason])
      if (tip) tip.textContent = exitTip(e)
      onSelect(e)
    })
    return c
  })
  bar.querySelectorAll('.chip').forEach((c) => c.remove())
  chips.forEach((c) => bar.insertBefore(c, tip ?? null))
  if (chips[0]) chips[0].classList.add('on')
  if (active[0]) goScene(REASON[active[0].reason]) // 面板与高亮的 chip 同步（原型默认显示「违约清退」）
  if (tip) tip.textContent = active[0] ? exitTip(active[0]) : '当前没有进行中的退租单'
  onSelect(active[0] ?? null)
}
