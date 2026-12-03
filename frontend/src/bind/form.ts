// 通用表单弹层：复用原型的 .modal / .f-grid 样式，替代浏览器原生 prompt。
// 校验在弹层内就地提示，通过才关闭并返回值；取消 / ✕ / 点遮罩 / Esc 返回 null。
type Any = Record<string, any>

export interface Field {
  key: string
  label: string
  type?: 'text' | 'date' | 'number' | 'select'
  required?: boolean
  value?: string
  placeholder?: string
  options?: { value: string; label: string }[]
  full?: boolean
  min?: number
}
export interface RowsSpec {
  key: string
  title: string
  columns: Field[]
  hint?: string
  /** 行内规则：任一格有值时，这些列必填（如「扣项须有依据」） */
  requiredWhenUsed?: string[]
}
export interface FormSpec {
  title: string
  sub?: string
  fields: Field[]
  rows?: RowsSpec
  submit?: string
  danger?: boolean
}

const DATE_RE = /^\d{4}-\d{2}-\d{2}$/

export function validateValues(spec: FormSpec, v: Any): string | null {
  for (const f of spec.fields) {
    const s = String(v[f.key] ?? '').trim()
    if (f.required && !s) return `请填写「${f.label}」`
    if (!s) continue
    if (f.type === 'date' && (!DATE_RE.test(s) || Number.isNaN(Date.parse(s)))) return `「${f.label}」格式须为 YYYY-MM-DD`
    if (f.type === 'number') {
      const n = Number(s)
      if (!Number.isFinite(n)) return `「${f.label}」须为数字`
      if (f.min !== undefined && n < f.min) return `「${f.label}」不得小于 ${f.min}`
    }
  }
  if (spec.rows) {
    const rows = (v[spec.rows.key] as Any[]) ?? []
    for (const [i, r] of rows.entries()) {
      const used = spec.rows.columns.some((c) => String(r[c.key] ?? '').trim())
      if (!used) continue
      for (const c of spec.rows.columns) {
        const s = String(r[c.key] ?? '').trim()
        const must = c.required || spec.rows.requiredWhenUsed?.includes(c.key)
        if (must && !s) return `${spec.rows.title}第 ${i + 1} 行：请填写「${c.label}」`
        if (s && c.type === 'number' && !Number.isFinite(Number(s))) return `${spec.rows.title}第 ${i + 1} 行：「${c.label}」须为数字`
      }
    }
  }
  return null
}

const el = <K extends keyof HTMLElementTagNameMap>(tag: K, cls?: string, text?: string, style?: string) => {
  const e = document.createElement(tag)
  if (cls) e.className = cls
  if (text !== undefined) e.textContent = text
  if (style) e.setAttribute('style', style)
  return e
}

function control(f: Field): HTMLInputElement | HTMLSelectElement {
  if (f.type === 'select') {
    const s = document.createElement('select')
    for (const o of f.options ?? []) {
      const op = document.createElement('option')
      op.value = o.value
      op.textContent = o.label
      s.append(op)
    }
    if (f.value !== undefined) s.value = f.value
    return s
  }
  const i = document.createElement('input')
  i.value = f.value ?? ''
  if (f.placeholder) i.placeholder = f.placeholder
  if (f.type === 'date' && !f.placeholder) i.placeholder = 'YYYY-MM-DD'
  if (f.type === 'number') i.inputMode = 'decimal'
  return i
}

function labelled(f: Field, c: HTMLElement): HTMLElement {
  const box = el('div', f.full ? 'full' : undefined)
  const l = el('label', undefined, f.label)
  if (f.required) l.append(el('span', 'req', '*'))
  box.append(l, c)
  return box
}

export function openForm(spec: FormSpec): Promise<Any | null> {
  return new Promise((resolve) => {
    const mask = el('div', 'modal-mask on')
    const modal = el('div', 'modal', undefined, spec.rows ? 'width:640px' : 'width:480px')
    const head = el('div', 'm-head')
    const x = el('span', 'x', '✕')
    head.append(el('span', 't', spec.title), ...(spec.sub ? [el('span', undefined, spec.sub, 'font-size:11.5px;color:#8a96ad;margin-left:10px')] : []), x)
    const body = el('div', 'm-body')
    const grid = el('div', 'f-grid')
    const inputs = new Map<string, HTMLInputElement | HTMLSelectElement>()
    for (const f of spec.fields) {
      const c = control(f)
      inputs.set(f.key, c)
      grid.append(labelled(f, c))
    }
    body.append(grid)

    const rowEls: { cells: Map<string, HTMLInputElement | HTMLSelectElement>; box: HTMLElement }[] = []
    let rowsBox: HTMLElement | null = null
    const addRow = () => {
      if (!spec.rows || !rowsBox) return
      const cells = new Map<string, HTMLInputElement | HTMLSelectElement>()
      const box = el('div', 'f-grid', undefined, `grid-template-columns:${spec.rows.columns.map((c) => (c.key === 'basis' ? '2fr' : '1fr')).join(' ')} 28px;margin-bottom:8px;align-items:end`)
      for (const c of spec.rows.columns) {
        const ctl = control({ ...c, value: '' })
        cells.set(c.key, ctl)
        box.append(labelled({ ...c, required: false }, ctl))
      }
      const del = el('span', 'x', '✕', 'cursor:pointer;color:#8a96ad;padding-bottom:7px;text-align:center')
      del.title = '删除此行'
      del.addEventListener('click', () => { const i = rowEls.findIndex((r) => r.box === box); if (i >= 0) rowEls.splice(i, 1); box.remove() })
      box.append(del)
      rowEls.push({ cells, box })
      rowsBox.append(box)
    }
    if (spec.rows) {
      body.append(el('div', 'f-sec', spec.rows.title, 'margin-top:16px'))
      rowsBox = el('div')
      body.append(rowsBox)
      const add = el('span', 'lnk', '＋ 添加一行')
      add.addEventListener('click', addRow)
      body.append(add)
      if (spec.rows.hint) body.append(el('div', 'hint', spec.rows.hint, 'margin-top:10px'))
    }
    const err = el('div', undefined, '', 'color:var(--bad);font-size:12px;margin-top:12px;min-height:16px')
    body.append(err)

    const foot = el('div', 'm-foot')
    const cancel = el('button', 'btn btn-o', '取消')
    const ok = el('button', `btn ${spec.danger ? 'btn-w' : 'btn-p'}`, spec.submit ?? '确定')
    foot.append(cancel, ok)
    modal.append(head, body, foot)
    mask.append(modal)

    const close = (v: Any | null) => { document.removeEventListener('keydown', onKey, true); mask.remove(); resolve(v) }
    const collect = (): Any => {
      const v: Any = {}
      inputs.forEach((c, k) => (v[k] = c.value.trim()))
      if (spec.rows) {
        v[spec.rows.key] = rowEls
          .map((r) => Object.fromEntries(Array.from(r.cells, ([k, c]) => [k, c.value.trim()])))
          .filter((r) => Object.values(r).some(Boolean))
      }
      return v
    }
    const submit = () => {
      const v = collect()
      const m = validateValues(spec, v)
      if (m) { err.textContent = m; return }
      close(v)
    }
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') { e.stopPropagation(); close(null) }
      else if (e.key === 'Enter' && (e.target as HTMLElement).tagName === 'INPUT') { e.preventDefault(); submit() }
    }
    document.addEventListener('keydown', onKey, true)
    x.addEventListener('click', () => close(null))
    cancel.addEventListener('click', () => close(null))
    ok.addEventListener('click', submit)
    mask.addEventListener('mousedown', (e) => { if (e.target === mask) close(null) })
    document.body.append(mask)
    inputs.values().next().value?.focus()
  })
}
