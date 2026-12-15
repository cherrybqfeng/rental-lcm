// 表单规格与校验（纯函数）。弹层组件按规格渲染，校验不过就地提示。
export type Any = Record<string, any>

export interface Field {
  key: string
  label: string
  type?: 'text' | 'date' | 'number' | 'select' | 'textarea' | 'multiselect' | 'file'
  required?: boolean
  value?: string
  /** 多选字段的默认选中项 */
  values?: string[]
  placeholder?: string
  options?: { value: string; label: string }[]
  full?: boolean
  min?: number
  /** 数值字段上限（含），用于强校验如核销金额不得超过未收余额 */
  max?: number
  maxLength?: number
  /** 只带值不渲染（如主键、外键） */
  hidden?: boolean
  /** 只读展示，不可编辑（值仍会随表单提交） */
  disabled?: boolean
  /** 分组标题：同一 section 的字段连续排列时共用一个小标题 */
  section?: string
  /** 文件字段的 accept，如 .docx */
  accept?: string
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
  wide?: boolean
  /** 标题单行显示（如核销弹窗带长账单号时避免折行） */
  titleNoWrap?: boolean
  /** 提交处理：返回错误文案则弹层保持打开并就地显示（如服务端校验失败），不丢已填内容 */
  onSubmit?: (values: Any) => Promise<string | void>
}

const DATE_RE = /^\d{4}-\d{2}-\d{2}$/
export const isDate = (s: string) => DATE_RE.test(s) && !Number.isNaN(Date.parse(s)) && new Date(s).toISOString().slice(0, 10) === s

export function validateValues(spec: FormSpec, v: Any): string | null {
  for (const f of spec.fields) {
    const raw = v[f.key]
    if (f.type === 'file') {
      if (f.required && !(raw instanceof File) && !raw?.name) return `请上传「${f.label}」`
      if ((raw instanceof File || raw?.name) && f.accept) {
        const ok = f.accept.split(',').some((a) => String(raw.name).toLowerCase().endsWith(a.trim().toLowerCase()))
        if (!ok) return `「${f.label}」仅支持 ${f.accept} 格式`
      }
      continue
    }
    const s = String(raw ?? '').trim()
    if (f.required && !s) return `请填写「${f.label}」`
    if (!s) continue
    if (f.type === 'date' && !isDate(s)) return `「${f.label}」格式须为 YYYY-MM-DD`
    if (f.maxLength && s.length > f.maxLength) return `「${f.label}」不得超过 ${f.maxLength} 字`
    if (f.type === 'number') {
      const n = Number(s)
      if (!Number.isFinite(n)) return `「${f.label}」须为数字`
      if (f.min !== undefined && n < f.min) return `「${f.label}」不得小于 ${f.min}`
      if (f.max !== undefined && n > f.max) return `「${f.label}」不得超过 ${f.max}`
    }
  }
  if (spec.rows) {
    const rows = (v[spec.rows.key] as Any[]) ?? []
    for (const [i, r] of rows.entries()) {
      if (!spec.rows.columns.some((c) => String(r[c.key] ?? '').trim())) continue
      for (const c of spec.rows.columns) {
        const s = String(r[c.key] ?? '').trim()
        if ((c.required || spec.rows.requiredWhenUsed?.includes(c.key)) && !s) return `${spec.rows.title}第 ${i + 1} 行：请填写「${c.label}」`
        if (s && c.type === 'number' && !Number.isFinite(Number(s))) return `${spec.rows.title}第 ${i + 1} 行：「${c.label}」须为数字`
      }
    }
  }
  return null
}
